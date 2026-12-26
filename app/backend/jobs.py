from pathlib import Path
import json,logging,threading,os
from typing import Literal
from itertools import islice
from fastapi import APIRouter,Depends,Query,UploadFile
from db import tx,DATA,uid,iso,dump,PG
from auth import engine,Form,editor,current,fail
from live import fetch,physical
from parse import KEYS,guess,headers_ok,raw,rows
from report import Stats,export

router=APIRouter(prefix="/api/v1")
stop=threading.Event()
wake=threading.Event()
MIN_FREE=600*1024**2
def disk_free():
    s=os.statvfs(DATA)
    return s.f_bavail*s.f_frsize
class Run(Form):
    mapping:dict[str,str]
    models:list[Literal["xgb","ae"]]

def job(q,u,id,ready=False):
    v=q.one("select * from analysis_jobs where org=:o and id=:i",o=u["org"],i=id)
    if not v:fail("تحلیل پیدا نشد",404)
    if ready and v["status"]!="completed":fail("گزارش هنوز آماده نیست",409)
    return v

def public(v):
    v=v.copy()
    v.pop("file_path",None)
    for k in ["headers","models","mapping","summary"]:
        if v.get(k):v[k]=json.loads(v[k])
    return v

@router.post("/analyses/upload")
def upload(file:UploadFile,u=Depends(editor)):
    name=(file.filename or "").replace("\\","/").split("/")[-1]
    ext=Path(name).suffix.lower()[1:]
    if len(name)>150 or ext not in ("csv","json","txt","log"):fail("فقط فایل متنی CSV، JSON، TXT یا LOG پشتیبانی می‌شود")
    id=uid();org=u["org"]
    folder=DATA/"uploads"/org
    folder.mkdir(parents=True,exist_ok=True)
    dest=folder/(id+".data")
    start=iso()[:7]+"-01"
    try:
        if disk_free()<MIN_FREE+u["max_mb"]*1024**2:
            fail("فضای ذخیره‌سازی سرور برای تحلیل جدید کافی نیست",507)
        with dest.open("xb") as f:
            while chunk:=file.file.read(65536):
                if disk_free()<MIN_FREE+len(chunk):fail("فضای ذخیره‌سازی سرور کافی نیست",507)
                if f.tell()+len(chunk)>u["max_mb"]*1024**2:fail("حجم فایل بیشتر از سقف پلن است",413)
                if b'\x00' in chunk:fail("فایل باینری پذیرفته نمی‌شود")
                f.write(chunk)
        first=next(raw(dest,ext),None)
        if not first:fail("فایل خالی است")
        headers=list(first)
        with tx(True,org) as q:
            if q.one("select count(*) n from audit_log where org=:o and created_at>=:t and action='analysis.upload'",o=org,t=start)["n"]>=u["max_jobs"]:fail("سهمیهٔ تحلیل ماهانه تکمیل شده است",429)
            q.put("analysis_jobs",id=id,org=org,file_name=name,file_path=dest.name,file_format=ext,status="uploaded",headers=dump(headers),mapping=dump(guess(headers)),created_at=iso())
            q.audit(u,"analysis.upload")
            return public(job(q,u,id))
    except Exception as e:
        dest.unlink(missing_ok=True)
        if isinstance(e,ValueError):fail(str(e))
        raise

@router.get("/analyses")
def listing(u=Depends(current)):
    with tx() as q:
        return [public(r) for r in q.all("select id,file_name,status,total_rows,created_at,completed_at,error,models from analysis_jobs where org=:o order by created_at desc",o=u["org"])]
@router.get("/analyses/{id}")
def info(id:str,u=Depends(current)):
    with tx() as q:return public(job(q,u,id))
@router.post("/analyses/{id}/run",status_code=202)
def run(id:str,data:Run,u=Depends(editor)):
    with tx(True,u["org"]) as q:
        j=public(job(q,u,id))
        if j["status"] not in ("uploaded","failed"):fail("این تحلیل قبلاً شروع شده است",409)
        if set(data.mapping)!=set(KEYS) or len(set(data.mapping.values()))!=3 or not set(data.mapping.values())<=set(j["headers"]):fail("برای زمان، دما و رطوبت سه ستون متفاوت انتخاب کنید")
        if not data.models or len(data.models)!=len(set(data.models)):fail("دست‌کم یک مدل را انتخاب کنید")
        q.run("update analysis_jobs set status='queued',total_rows=0,completed_at=null,error=null,mapping=:m,models=:a where org=:o and id=:i",m=dump(data.mapping),a=dump(data.models),o=u["org"],i=id)
        q.audit(u,"analysis.run")
    wake.set()
    return {"id":id,"status":"queued"}
@router.delete("/analyses/{id}")
def delete(id:str,u=Depends(editor)):
    with tx(True,u["org"]) as q:
        j=job(q,u,id)
        if j["status"] in ("queued","processing"):fail("تا پایان پردازش صبر کنید",409)
        q.run("delete from analysis_jobs where org=:o and id=:i",o=u["org"],i=id)
        q.audit(u,"analysis.delete")
        (DATA/"uploads"/u["org"]/j["file_path"]).unlink(missing_ok=True)
    return {"ok":True}

@router.get("/analyses/{id}/results")
def results(id:str,flagged:bool=False,limit:int=Query(50,ge=1,le=1000),offset:int=Query(0,ge=0),u=Depends(current)):
    with tx() as q:
        job(q,u,id,True)
        r=q.all("select result from analysis_results where org=:o and analysis_id=:i and (:f=0 or final_status!='normal') order by row_number limit :n offset :s",o=u["org"],i=id,n=limit,f=int(flagged),s=offset)
        return [json.loads(a["result"]) for a in r]

def iterate(id,org):
    with tx() as q:
        cursor=q.run("select result from analysis_results where org=:o and analysis_id=:i order by row_number",o=org,i=id)
        for item in cursor:yield json.loads(item[0])

@router.get("/analyses/{id}/report")
def report(id:str,format:Literal["json","csv","pdf"]="json",u=Depends(current)):
    with tx() as q:j=public(job(q,u,id,True))
    if format=="json":return j["summary"]
    return export(iterate(id,u["org"]),format,id)

@router.get("/devices/{id}/report")
def device_report(id:str,format:Literal["csv","pdf"]="csv",u=Depends(current)):
    with tx() as q:readings=fetch(q,u,id,limit=50000)
    if not readings:fail("داده‌ای ثبت نشده است")
    return export(readings,format,id)

def analyze(j):
    o,id=j["org"],j["id"]
    st=Stats()
    samples=rows(DATA/"uploads"/o/j["file_path"],j["file_format"],json.loads(j["mapping"]))
    plot=[];step=1
    while chunk:=list(islice(samples,1000)):
        if stop.is_set():return
        if disk_free()<MIN_FREE+4*1024**2:raise ValueError("فضای ذخیره‌سازی سرور برای ادامهٔ تحلیل کافی نیست")
        preds=engine.predict([[a["temperature"],a["humidity"]] for a in chunk],json.loads(j["models"]))
        batch=[]
        for row,pred in zip(chunk,preds):
            data={**row,**physical(row,pred)}
            if st.total%step==0:plot.append(data)
            if len(plot)>500:plot=plot[::2];step*=2
            st.add(data)
            batch.append(dict(analysis_id=id,org=o,row_number=row["row_number"],timestamp=row["timestamp"],final_status=pred["final_status"],result=dump(data)))
        with tx(True) as q:
            q.many("analysis_results",batch)
            q.run("update analysis_jobs set total_rows=:n where org=:o and id=:i",o=o,i=id,n=st.total)
    if plot and plot[-1]["row_number"]!=data["row_number"]:plot.append(data)
    summary={**st.result(),"series":plot,"model":engine.cfg}
    with tx(True) as q:q.run("update analysis_jobs set status='completed',summary=:s,completed_at=:t where org=:o and id=:i",s=dump(summary),t=iso(),o=o,i=id)

def process():
    with tx(True) as q:
        j=q.one("select * from analysis_jobs where status='queued' order by created_at limit 1"+(" for update skip locked" if PG else ""))
        if not j:return False
        o,id=j["org"],j["id"]
        q.run("update analysis_jobs set status='processing' where org=:o and id=:i",o=o,i=id)
        q.run("delete from analysis_results where org=:o and analysis_id=:i",o=o,i=id)
    try:analyze(j)
    except Exception as e:
        if not isinstance(e,ValueError):logging.exception("Analysis failure %s",id)
        with tx(True) as q:
            q.run("delete from analysis_results where org=:o and analysis_id=:i",o=o,i=id)
            q.run("update analysis_jobs set status='failed',total_rows=0,completed_at=:t,error=:e where org=:o and id=:i",o=o,i=id,t=iso(),e=str(e)[:250] if isinstance(e,ValueError) else "خطای پردازش فایل")
    return True

def worker():
    while not stop.is_set():
        wake.clear()
        try:
            if process():continue
        except Exception:logging.exception("Queue unavailable")
        wake.wait(4)

