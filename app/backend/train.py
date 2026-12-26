"""Offline reference training, never launched by the API."""
import argparse,csv,io,zipfile,json
from pathlib import Path
from itertools import islice
import numpy as np
import torch
from engine import net, ART

def samples(path):
    with zipfile.ZipFile(path) as z:
        if len(z.namelist())==1 and z.namelist()[0].endswith(".zip"):
            z=zipfile.ZipFile(io.BytesIO(z.read(z.namelist()[0])))
        for name in sorted(z.namelist()):
            if '/AD_Dataset/Benign/' not in name or not name.endswith('.csv'):continue
            rows={}
            with z.open(name) as f:
                for row in islice(csv.DictReader(io.TextIOWrapper(f,encoding="utf-8-sig")),20000):
                    d=rows.setdefault(row["timestamp"],{})
                    for k in ("temperature","humidity"):
                        if row[k]: d[k]=float(row[k])
            values=[[r["temperature"],r["humidity"]] for _,r in sorted(rows.items()) if len(r)==2 and -40<=r["temperature"]<=80 and 0<r["humidity"]<=100]
            if len(values)>100:
                yield np.array(values,dtype=np.float32)

def exact_tree(x,g,h,depth=0):
    # Exact greedy split, binary logistic second-order objective, L2=1, min child weight=4.
    G,H=g.sum(),h.sum()
    leaf={"leaf":float(-.13*G/(H+1))}
    if depth>=4 or H<8:return leaf
    best=0
    for f in range(x.shape[1]):
        order=np.argsort(x[:,f])
        v=x[order,f]
        gl,hl=np.cumsum(g[order])[:-1],np.cumsum(h[order])[:-1]
        gains=.5*(gl**2/(hl+1)+(G-gl)**2/(H-hl+1)-G**2/(H+1))
        gains[(v[1:]<=v[:-1])|(hl<4)|(H-hl<4)]=-1
        k=int(np.argmax(gains))
        if gains[k]>best:
            best,j,at=gains[k],f,float(v[k+1])
    if best<=0:return leaf
    mask=x[:,j]<at
    return {"f":j,"at":at,"left":exact_tree(x[mask],g[mask],h[mask],depth+1),
            "right":exact_tree(x[~mask],g[~mask],h[~mask],depth+1)}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("archive",type=Path)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--native",action="store_true")
    args=ap.parse_args()
    folder=args.out
    folder.mkdir(exist_ok=True,parents=True)
    if (folder/'model_config.json').exists():raise SystemExit("Use a fresh output directory.")
    parts=list(samples(args.archive))
    if not parts: raise SystemExit("Expected UIA-IOT-IDS AD_Dataset/Benign")
    tr=np.concatenate([a[:int(len(a)*.8)] for a in parts])
    val=np.concatenate([a[int(len(a)*.8):] for a in parts])
    mean,scale=tr.mean(0,dtype=np.float64).astype('float32'),tr.std(0,dtype=np.float64).astype('float32')
    rng=np.random.default_rng(41)
    torch.manual_seed(41)
    tr=tr[rng.permutation(len(tr))[:24000]]
    bad=tr.copy()
    j=rng.integers(2,size=len(bad))
    bad[np.arange(len(tr)),j]+=rng.choice([-1,1],len(tr))*rng.uniform(7,24,len(tr))*(1+j)
    X=(np.concatenate([tr,bad])-mean)/scale
    Y=np.repeat([0.,1.],len(tr))
    if args.native:
        from xgboost import XGBClassifier
        m=XGBClassifier(n_estimators=40,max_depth=4,learning_rate=.13,tree_method="exact",min_child_weight=4,n_jobs=2)
        m.fit(X,Y)
        m.save_model(folder/"xgboost.ubj")
    else:
        from engine import tree_score
        trees=[]; z=np.zeros(len(Y))
        for _ in range(40):
            p=1/(1+np.exp(-z))
            tree=exact_tree(X,p-Y,p*(1-p))
            tree_score(tree,X,z,np.arange(len(Y)))
            trees.append(tree)
        (folder/"trees.json").write_text(json.dumps(trees,separators=(',',':')))
    model=net()
    opt=torch.optim.Adam(model.parameters(),lr=.004)
    data=torch.from_numpy(X[:len(tr)])
    for _ in range(45):
        for t in data[torch.randperm(len(data))].split(256):
            loss=(model(t)-t).square().mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
    model.eval()
    with torch.no_grad():
        v=torch.from_numpy((val-mean)/scale)
        th=float(torch.quantile((model(v)-v).square().mean(1),.995))
    torch.save(model.state_dict(),folder/"autoencoder.pt")
    kind="xgboost" if args.native else "numpy-exact"
    cfg=dict(features=["temperature","humidity"],classes=["normal","deviation"],window=1,
             architecture="tanh-2-12-1-12-2",preprocessing="standard",mean=mean.tolist(),scale=scale.tolist(),
             backend=kind,version="uia-pilot-1-"+kind,confidence=.75,threshold=th,
             normal_train=len(tr),synthetic_train=len(bad),validation=len(val),experimental=True,
             source="UIA-IOT-IDS AD_Dataset Benign, first 20000 rows per file, per-file chronological 80/20 split. Synthetic offsets for positive class. AE threshold: 99.5th percentile on held-out benign data.")
    (folder/"model_config.json").write_text(json.dumps(cfg,indent=2))
    print(cfg)
if __name__=="__main__": main()

