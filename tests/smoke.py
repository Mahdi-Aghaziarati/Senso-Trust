import os,sys,time,tempfile,uuid
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"backend"))
tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ.update(RP_DATA=tmp.name,RP_PLAN="Free",RP_DEMO="1",RP_HTTPS="0")
os.environ.pop("DATABASE_URL",None)
from main import app
from db import iso,tx,DB
from fastapi.testclient import TestClient
prefix="/api/v1"
def req(url,status=200,method="GET",client=None,**kw):
    r=(client or a).request(method,prefix+url,**kw)
    assert r.status_code==status,(url,r.status_code,r.text[:500])
    if r.headers.get("content-type","").startswith("application/json"):return r.json()
    return r.content

def post(url,data=None,status=200,**kw):return req(url,status,"POST",json=data,**kw)
def upload(body,name="test.csv"):
    return req("/analyses/upload",200,"POST",files={"file":(name,body,"text/plain")})

def run(j,models=["xgb","ae"],expected="completed"):
    path="/analyses/"+j['id']
    post(path+"/run",dict(mapping=j["mapping"],models=models),202)
    for _ in range(300):
        v=req(path)
        if v['status'] not in ["queued","processing"]:break
        time.sleep(.05)
    assert v["status"]==expected,v.get("error")
    return v
with TestClient(app) as a:
    b=TestClient(app)
    req("/devices",401)
    data={"email":"owner@example.test","password":"Password+78"}
    post("/auth/register",{**data,"name":"Company A"})
    post("/auth/register",{**data,"email":"other@example.test","name":"Company B"},client=b)
    post("/auth/logout")
    post("/auth/login",data)
    d=post("/devices",{"name":"Lab"})
    post("/devices",{"name":"Over limit"},400)
    req("/devices/"+d['id'],404,client=b)
    key={"X-Device-Key":d["api_key"]}
    p=dict(device_id=d["id"],temperature=35.8,humidity=41.1,timestamp="2026-12-25T10:02:00Z",sequence=1)
    post("/telemetry",p,401)
    live=post("/telemetry",p,headers=key)
    post("/telemetry",p,409,headers=key)
    assert req("/dashboard/summary")["online"]==1
    assert req("/devices/"+d['id']+"/readings")[0]['raw']==p
    alert=req("/alerts")[0]
    req("/alerts/"+alert["id"],404,"PATCH",client=b)
    req("/alerts/"+alert["id"],200,"PATCH")
    req("/devices/"+d["id"],200,"PATCH",json={"rotate":True})
    post("/telemetry",dict(p,sequence=2),401,headers=key)
    j=upload((root/"samples/lab.csv").read_bytes())
    path="/analyses/"+j["id"]
    for suffix in ["","/results","/report?format=csv"]:req(path+suffix,404,client=b)
    req(path,404,"DELETE",client=b)
    v=run(j)
    print("Report",v['total_rows'],v['summary']['flagged'],flush=True)
    assert v["total_rows"]==12
    r=req(path+"/results")[2]
    assert abs(live["reconstruction_error"]-r["reconstruction_error"])<1e-4
    assert r["xgboost_class"]==live["xgboost_class"]
    assert len(req(path+"/results?flagged=1"))==v["summary"]["flagged"]
    assert len(req(path+"/report?format=csv").splitlines())==13
    pdf=req(path+"/report?format=pdf")
    assert pdf.startswith(b"%PDF")
    req(path,200,"DELETE")
    assert not list(Path(tmp.name).glob("uploads/*/*.data"))
    j2=upload('[{"timestamp":"2026-01-01T01:23:00","temperature":25,"humidity":null},{"timestamp":"2026-01-01T01:23:00","temperature":null,"humidity":40}]',"a.json")
    assert run(j2,["ae"])["total_rows"]==1
    j3=upload("time;temp;rh\n2026-01-01T01:23:00;25;40\n2026-01-01T01:22:00;25;41","data.txt")
    assert "2" in run(j3,["xgb"],"failed")["error"]
    with tx(True) as q:q.run("update devices set last_seen='2020-01-01'")
    assert req("/dashboard/summary")["online"]==0
    post("/auth/demo")
    assert len(req("/devices"))==4
    auser=req("/auth/me")
    post("/users",{**data,"email":"viewer@example.test","role":"viewer"})
    post("/auth/login",{**data,"email":"viewer@example.test"})
    post("/devices",{"name":"Denied"},403)
    print("PASS — session, devices, tenant isolation, alerts, CSV/JSON/TXT, queue, PDF, deletion, role & quota")
DB.dispose()

