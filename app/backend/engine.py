"""Read a trusted local model bundle once. No uploaded model code is executed."""
import json
from pathlib import Path
import math
import numpy as np
import torch
from torch import nn

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "models"
torch.set_num_threads(2)

def net():
    return nn.Sequential(nn.Linear(2, 12), nn.Tanh(), nn.Linear(12, 1),
                         nn.Linear(1, 12), nn.Tanh(), nn.Linear(12, 2))

def decision(positive, anomaly):
    if positive:
        return "high" if anomaly else "review"
    return "anomaly" if anomaly else "normal"

def tree_score(node, x, out, ids):
    if "leaf" in node:
        out[ids] += node["leaf"]
        return
    mask = x[ids, node['f']] < node['at']
    tree_score(node['left'], x, out, ids[mask])
    tree_score(node['right'], x, out, ids[~mask])

def portable(trees, x):
    logits = np.zeros(len(x))
    for tree in trees:
        tree_score(tree, x, logits, np.arange(len(x)))
    return 1 / (1 + np.exp(-logits))

class Engine:
    def __init__(self, folder=ART):
        self.cfg = cfg = json.loads((folder / "model_config.json").read_text(encoding="utf8"))
        if (cfg["features"] != ["temperature","humidity"] or cfg["window"] != 1
            or cfg["classes"] != ["normal","deviation"] or cfg["preprocessing"] != "standard"
            or cfg['architecture'] != 'tanh-2-12-1-12-2' or not math.isfinite(cfg['threshold'])
            or cfg["threshold"] <= 0 or not 0.5 <= cfg["confidence"] <= 1):
            raise ValueError("Incompatible model contract")
        self.center, self.scale = (np.array(cfg[k],dtype=np.float32) for k in ("mean","scale"))
        if any(v.shape != (2,) or not np.isfinite(v).all() for v in (self.center,self.scale)) or (self.scale<=0).any():
            raise ValueError("Invalid scaler")
        self.ae = net()
        self.ae.load_state_dict(torch.load(folder / "autoencoder.pt", map_location="cpu", weights_only=True))
        self.ae.eval()
        self.xgb = None
        if cfg["backend"] == "xgboost":
            from xgboost import XGBClassifier
            self.xgb = XGBClassifier(n_jobs=1)
            self.xgb.load_model(folder / "xgboost.ubj")
            if self.xgb.n_features_in_ != len(self.center):
                raise ValueError("Bad feature count")
        elif cfg["backend"] == "numpy-exact":
            self.trees = json.loads((folder / "trees.json").read_text())
        else:
            raise ValueError("Unknown classifier")

    @torch.inference_mode()
    def predict(self, values, models=("xgb","ae")):
        if not models or not set(models) <= {"xgb","ae"}:
            raise ValueError("انتخاب مدل معتبر نیست")
        x = (np.asarray(values, dtype=np.float32)-self.center)/self.scale
        if x.ndim!=2 or x.shape[1]!=2 or not np.isfinite(x).all():
            raise ValueError("ویژگی‌های ورودی نامعتبر است")
        p = err = None
        if "xgb" in models:
            p = self.xgb.predict_proba(x)[:,1] if self.xgb is not None else portable(self.trees,x)
        if "ae" in models:
            t = torch.from_numpy(x)
            err = (self.ae(t)-t).square().mean(1).numpy()
        if any(a is not None and not np.isfinite(a).all() for a in (p,err)):
            raise ValueError("خروجی مدل نامعتبر است")
        out = []
        for i in range(len(x)):
            prob = float(p[i]) if p is not None else None
            positive = prob is not None and prob >= self.cfg["confidence"]
            cls = ("deviation" if prob>=.5 else "normal") if prob is not None else None
            e = float(err[i]) if err is not None else None
            threshold = self.cfg["threshold"] if e is not None else None
            anom = e > threshold if e is not None else None
            reasons = []
            if positive: reasons.append("classifier")
            if anom: reasons.append("reconstruction")
            out.append(dict(xgboost_class=cls,xgboost_probabilities={"normal":1-prob,"deviation":prob} if prob is not None else None,
                            reconstruction_error=e, threshold=threshold,is_anomaly=anom,
                            final_status=decision(positive,anom),reasons=reasons,model_version=self.cfg['version']))
        return out

