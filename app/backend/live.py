import math,datetime as dt,random,secrets,json,hmac,os
from fastapi import APIRouter,Depends,Header,Query
from pydantic import Field
from typing import Literal
from db import tx,uid,digest,now,iso,dump,DATA
from auth import engine,Form,editor,current,fail,cutoff
from parse import stamp

router=APIRouter(prefix="/api/v1")
class Device(Form):
    name:str=Field(min_length=1,max_length=70)
    location:str=Field(default="",max_length=70)
    kind:Literal["DHT22"]="DHT22"
    sensor_count:int=Field(default=1,ge=1,le=1)
    connection_mode:Literal["https","mqtt"]="https"
class Update(Form):
    name:str|None=Field(None,min_length=1,max_length=70)
    location:str|None=Field(None,max_length=70)
    kind:Literal["DHT22"]|None=None
    sensor_count:int|None=Field(None,ge=1,le=1)
    connection_mode:Literal["https","mqtt"]|None=None
    active:bool|None=None
    rotate:bool=False
    reset_sequence:bool=False
class Payload(Form):
    device_id:str=Field(min_length=1,max_length=64)
    timestamp:str=Field(max_length=50)
    temperature:float=Field(strict=True,allow_inf_nan=False,ge=-1e6,le=1e6)
    humidity:float=Field(strict=True,allow_inf_nan=False,ge=-1e6,le=1e6)
    sequence:int=Field(strict=True,ge=0,le=2**63-1)

def device(q,u,id):
    d=q.one("select * from devices where org=:o and id=:i",o=u["org"],i=id)
    if not d:fail("دستگاه یافت نشد",404)
    return d
def view(d,u):
    d=d.copy()
    d.pop("key_hash",None)
    d["online"]=bool(d['active'] and d["last_seen"] and d["last_seen"]>=iso(now()-dt.timedelta(minutes=5)))
    d["latest"]=json.loads(d["latest"]) if d["latest"] and d["last_seen"]>=cutoff(u) else None
    return d
def new(q,u,data):
    key=secrets.token_urlsafe(32)
    d=dict(org=u["org"],id=uid(),**data,key_hash=digest(key),active=1,created_at=iso())
    q.put("devices",**d)
    return d,key

def physical(r,p):
    if not -40<=r["temperature"]<=80 or not 0<=r["humidity"]<=100:
        p["reasons"].append("range")
    if p["reasons"] and p["final_status"]=="normal":p["final_status"]="review"
    return p

def store(q,d,readings):
    space=os.statvfs(DATA)
    if space.f_bavail*space.f_frsize<600*1024**2+len(readings)*8192:
        fail("فضای ذخیره‌سازی سرور کافی نیست",507)
    o,i=d["org"],d["id"]
    preds=engine.predict([[r['temperature'],r['humidity']] for r in readings])
    batch=[];results=[];warn=[]
    for r,p in zip(readings,preds):
        at,ts,seq=r["received_at"],r["timestamp"],r['sequence']
        rid,pid=uid(),uid()
        if d.get("last_sequence") is not None and seq>d["last_sequence"]+1:p["reasons"].append("gap")
        if d.get("last_time") and ts<=d["last_time"]:p["reasons"].append("clock")
        if abs((dt.datetime.fromisoformat(at)-dt.datetime.fromisoformat(ts)).total_seconds())>600:p["reasons"].append("skew")
        physical(r,p)
        batch.append(dict(id=rid,org=o,device_id=i,timestamp=ts,received_at=at,temperature=r["temperature"],humidity=r["humidity"],sequence=seq,raw=dump(r["raw"])))
        last={**r,**p}
        last.pop("raw")
        results.append(dict(id=pid,org=o,device_id=i,reading_id=rid,created_at=at,final_status=p["final_status"],model_version=p["model_version"],result=dump(last)))
        if p["reasons"]:warn.append(dict(id=uid(),org=o,device_id=i,prediction_id=pid,severity=p["final_status"],message=dump(p["reasons"]),created_at=at))
        d.update(last_sequence=seq,last_time=ts)
    q.many("sensor_readings",batch)
    q.many("model_predictions",results)
    q.many("alerts",warn)
    q.run("update devices set last_seen=:a,last_time=:t,last_sequence=:s,latest=:l where org=:o and id=:i",a=at,t=ts,s=seq,l=dump(last),o=o,i=i)
    return last

def seed(q,u):
    rng=random.Random(179)
    start=now()
    for j,(name,place) in enumerate([("Lab-01","آزمایشگاه اصلی"),("Rack-02","اتاق سرور"),("Green-03","گلخانه"),("Store-04","انبار")]):
        d,_=new(q,u,dict(name=name,location=place,kind="DHT22",sensor_count=1,connection_mode="https"))
        rows=[]
        for k in range(97):
            t=round(24.3+.62*math.sin(k/8+j)+.21*math.sin(k*.47)+rng.uniform(-.15,.15),2)
            h=round(40.7+1.55*math.cos(k/5+j)+.67*math.sin(k*.39)+rng.uniform(-.25,.25),2)
            if (j,k) in [(0,27),(0,71),(1,95),(1,96),(2,48)]:t+=8+j
            ts=iso(start-dt.timedelta(minutes=15*(96-k)+(98 if j==3 else j)))
            rec=dict(timestamp=ts,temperature=t,humidity=h,sequence=k)
            rows.append(dict(**rec,received_at=ts,raw={**rec,"simulated":True}))
        store(q,d,rows)

@router.post("/devices")
def add(data:Device,u=Depends(editor)):
    with tx(True,u["org"]) as q:
        if q.one("select count(*) n from devices where org=:o",o=u["org"])["n"]>=u["max_devices"]:fail("سقف تعداد دستگاه‌های پلن پر است")
        d,key=new(q,u,data.model_dump())
        q.audit(u,"device.create")
        return {"id":d["id"],"api_key":key,"name":d["name"],"connection_mode":d["connection_mode"]}

@router.get("/devices")
def devices(u=Depends(current)):
    with tx() as q:return [view(d,u) for d in q.all("select * from devices where org=:o order by created_at",o=u["org"])]

@router.get("/devices/{id}")
def detail(id:str,u=Depends(current)):
    with tx() as q:return view(device(q,u,id),u)

@router.patch("/devices/{id}")
def edit(id:str,data:Update,u=Depends(editor)):
    with tx(True,u["org"]) as q:
        d=device(q,u,id)
        key=secrets.token_urlsafe(32) if data.rotate else None
        d.update(data.model_dump(exclude_none=True,exclude={"rotate","reset_sequence"}))
        q.run("update devices set name=:name,location=:loc,kind=:kind,sensor_count=:count,connection_mode=:mode,active=:active,key_hash=:key,last_sequence=:seq where id=:i and org=:o",
            name=d['name'],loc=d['location'],kind=d['kind'],count=d['sensor_count'],mode=d['connection_mode'],active=int(d['active']),key=digest(key) if key else d['key_hash'],
            seq=None if data.reset_sequence else d['last_sequence'],i=id,o=u["org"])
        q.audit(u,"device.rotate" if key else "device.update")
        return {"id":id,"name":d["name"],"api_key":key,"connection_mode":d["connection_mode"]}

@router.delete("/devices/{id}")
def remove(id:str,u=Depends(editor)):
    with tx(True,u["org"]) as q:
        device(q,u,id)
        for table in ("alerts","model_predictions","sensor_readings"):
            q.run(f"delete from {table} where org=:o and device_id=:i",o=u["org"],i=id)
        q.run("delete from devices where org=:o and id=:i",o=u["org"],i=id)
        q.audit(u,"device.delete")
    return {"ok":True}

@router.post("/telemetry")
def telemetry(r:Payload,x_device_key:str=Header(default="",max_length=128)):
    try:ts=stamp(r.timestamp)
    except ValueError as e:fail(str(e))
    with tx(True) as q:
        from db import PG
        d=q.one("select * from devices where id=:i"+(" for update" if PG else ""),i=r.device_id)
        if not d or not d["active"] or not hmac.compare_digest(d["key_hash"],digest(x_device_key)):fail("کلید دستگاه نامعتبر یا لغو شده است",401)
        if d["last_sequence"] is not None and r.sequence<=d["last_sequence"]:fail("شمارهٔ پیام تکراری یا قدیمی است",409)
        return store(q,d,[dict(timestamp=ts,temperature=r.temperature,humidity=r.humidity,sequence=r.sequence,raw=r.model_dump(),received_at=iso())])

def fetch(q,u,id,hours=0,limit=1000,before=None):
    device(q,u,id)
    start=max(cutoff(u),iso(now()-dt.timedelta(hours=hours))) if hours else cutoff(u)
    rows=q.all("select result from model_predictions where org=:o and device_id=:i and created_at>=:t and created_at<:b order by created_at desc limit :n",o=u["org"],i=id,t=start,b=before or iso(),n=limit)
    return [json.loads(a["result"]) for a in reversed(rows)]

@router.get("/devices/{id}/predictions")
def history(id:str,hours:int=Query(0,ge=0,le=8760),limit:int=Query(1000,ge=1,le=5000),before:str|None=None,u=Depends(current)):
    with tx() as q:return fetch(q,u,id,hours,limit,before)

@router.get("/devices/{id}/readings")
def readings(id:str,limit:int=Query(1000,ge=1,le=5000),u=Depends(current)):
    with tx() as q:
        device(q,u,id)
        rows=q.all("select raw,received_at from sensor_readings where org=:o and device_id=:i and received_at>=:t order by received_at desc limit :n",o=u["org"],i=id,t=cutoff(u),n=limit)
        return [dict(raw=json.loads(a["raw"]),received_at=a["received_at"]) for a in reversed(rows)]

@router.get("/alerts")
def alerts(device_id:str|None=None,offset:int=Query(0,ge=0),active:bool=False,u=Depends(current)):
    with tx() as q:
        a=q.all("""select a.*,d.name,p.result from alerts a join devices d on d.id=a.device_id and d.org=a.org
                 join model_predictions p on p.id=a.prediction_id and p.org=a.org where a.org=:o and a.created_at>=:t
                 and (:d='' or a.device_id=:d) and (:c=0 or a.ack=0) order by a.created_at desc limit 100 offset :k""",
                 o=u["org"],t=cutoff(u),d=device_id or "",c=int(active),k=offset)
        return [{**r,"message":json.loads(r["message"]),"result":json.loads(r["result"])} for r in a]

@router.patch("/alerts/{id}")
def ack(id:str,u=Depends(editor)):
    with tx(True,u["org"]) as q:
        if not q.run("update alerts set ack=1 where org=:o and id=:i and created_at>=:t",o=u["org"],i=id,t=cutoff(u)).rowcount:fail("هشدار یافت نشد",404)
        q.audit(u,"alert.acknowledge")
    return {"ok":True}

@router.get("/dashboard/summary")
def summary(u=Depends(current)):
    ds=devices(u)
    with tx() as q:
        n=q.one("select count(*) n from alerts where org=:o and ack=0 and created_at>=:t",o=u["org"],t=cutoff(u))["n"]
        counts=q.all("select final_status,count(*) n from model_predictions where org=:o and created_at>=:t group by final_status",o=u["org"],t=iso(now()-dt.timedelta(days=1)))
    return dict(devices=ds,registered=len(ds),online=sum(d["online"] for d in ds),active_alerts=n,counts={r["final_status"]:r["n"] for r in counts})

