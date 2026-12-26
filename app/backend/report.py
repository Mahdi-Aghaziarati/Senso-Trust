import io,csv,os,threading
from collections import Counter
from fastapi.responses import Response,StreamingResponse
from db import DATA
os.environ.setdefault("MPLCONFIGDIR",str(DATA/"plot-cache"))
pdf_lock=threading.Lock()

class Stats:
    def __init__(self):
        self.total=self.flagged=self.anomalies=0
        self.counts=Counter()
        self.classes=Counter()
        self.conf=Counter()
        self.ranges=[]
        self.last=None
        self.intervals=0
        self.max_error=self.threshold=None
    def add(self,r):
        self.total+=1
        s=r['final_status']
        self.counts[s]+=1
        if r["xgboost_class"]:
            c=r["xgboost_class"]
            self.classes[c]+=1
            self.conf[c]+=r['xgboost_probabilities'][c]
        if r["is_anomaly"] is not None:
            self.anomalies+=int(r["is_anomaly"])
            self.max_error=max(self.max_error or 0,r["reconstruction_error"])
            self.threshold=r["threshold"]
        if s!="normal":
            self.flagged+=1
            if self.last is None:
                self.intervals+=1
                self.last={"start":r["timestamp"],"end":r["timestamp"],"count":0}
                if len(self.ranges)<200:self.ranges.append(self.last)
            self.last["end"]=r["timestamp"];self.last["count"]+=1
        else:self.last=None
    def result(self):
        return dict(total=self.total,flagged=self.flagged,percent=round(100*self.flagged/max(1,self.total),3),
            counts=self.counts,classes=self.classes,confidence={c:self.conf[c]/n for c,n in self.classes.items()},
            anomalies=self.anomalies,threshold=self.threshold,max_error=self.max_error,intervals=self.intervals,ranges=self.ranges)

def csv_lines(rows):
    keys=["row_number","timestamp","temperature","humidity","sequence","received_at","final_status","xgboost_class",
        "normal_confidence","deviation_confidence","reconstruction_error","threshold","is_anomaly","reasons","model_version"]
    s=io.StringIO()
    w=csv.writer(s)
    w.writerow(keys)
    yield "\ufeff"+s.getvalue()
    for i,r in enumerate(rows,1):
        probs=r["xgboost_probabilities"] or {}
        d={**r,"row_number":r.get("row_number",i),"normal_confidence":probs.get("normal"),
           "deviation_confidence":probs.get("deviation"),"reasons":" | ".join(r["reasons"])}
        s.seek(0);s.truncate(0)
        w.writerow([d.get(k) for k in keys])
        yield s.getvalue()

def export(rows,kind,id):
    hdr={"Content-Disposition":f'attachment; filename="RealityProof-{id[:10]}.{kind}"'}
    if kind=="csv":return StreamingResponse(csv_lines(rows),media_type="text/csv",headers=hdr)
    with pdf_lock:
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_pdf import FigureCanvasPdf
        stats=Stats();sample=[];marked=[];step=1
        for i,r in enumerate(rows):
            stats.add(r)
            if i%step==0:sample.append((i,r))
            if len(sample)>1200:sample=sample[::2];step*=2
            if r['final_status']!='normal' and len(marked)<13:marked.append((i+1,r))
        s=stats.result()
        fig=Figure(figsize=(8.27,11.69))
        def txt(x,y,label,size=10,color="#263658",bold=False):
            fig.text(x,y,label,fontsize=size,color=color,weight="bold" if bold else "normal")
        txt(.08,.933,"RealityProof     /     Sensor integrity report",18,"#5138bf",True)
        txt(.08,.898,"Reference    "+id+"    |    UTC",9)
        txt(.08,.847,f"Records   {s['total']:,}           Flagged   {s['flagged']:,}  ({s['percent']}%)           Intervals   {s['intervals']}",12,bold=True)
        txt(.08,.805,"Classifier     "+("     ".join(f"{k}: {v}  (mean confidence {s['confidence'][k]:.1%})" for k,v in s['classes'].items()) or "not run"))
        txt(.08,.778,("MLP autoencoder     "+(f"{s['anomalies']} anomalies     threshold {s['threshold']:.5f}     peak {s['max_error']:.5f}" if s["threshold"] is not None else "not run")))
        ax=fig.add_axes([.12,.535,.78,.175])
        for key,label,color in [("humidity","Humidity (%)","#008579"),("temperature","Temperature (C)","#6951d6")]:
            ax.plot([i+1 for i,r in sample],[r[key] for i,r in sample],lw=1,color=color,label=label)
        ax.legend(fontsize=8,ncol=2,loc="upper center",bbox_to_anchor=(.5,1.22),frameon=False)
        ax.tick_params(labelsize=8);ax.grid(alpha=.15);ax.set_xlabel("Sample index (overview)",size=8)
        txt(.08,.455,"First flagged samples",12,bold=True)
        txt(.08,.425,"Row          Timestamp (UTC)                   Status                 Trigger",9,bold=True)
        for j,(i,r) in enumerate(marked):
            y=.396-j*.022
            for x,v in zip([.08,.17,.44,.60],[r.get("row_number",i),r["timestamp"][:19],r["final_status"],", ".join(r["reasons"])]):txt(x,y,str(v),8)
        if not marked:txt(.08,.39,"No flagged records")
        if sample:txt(.08,.095,"Model    "+sample[0][1]["model_version"],8)
        txt(.08,.07,"Pilot model. Flags are not proof of an attack. See CSV for full, unabridged results.",8)
        stream=io.BytesIO()
        FigureCanvasPdf(fig).print_pdf(stream)
        return Response(stream.getvalue(),media_type="application/pdf",headers=hdr)

