import re,os,datetime as dt,secrets,hmac,time
from collections import deque
from threading import Lock
from fastapi import APIRouter,HTTPException,Request,Response,Depends
from pydantic import BaseModel,Field,ConfigDict
from sqlalchemy.exc import IntegrityError
from db import tx,now,iso,uid,digest,pw
from engine import Engine

router=APIRouter(prefix="/api/v1")
from pathlib import Path
from engine import ART
engine=Engine(Path(os.environ.get("RP_MODELS") or ART))
secure=os.getenv("RP_HTTPS","0")=="1"
demo_on=False
limits={}
mutex=Lock()
def fail(msg,status=400):raise HTTPException(status, msg)

def guard(key,n=30):
    with mutex:
        if len(limits)>2048:
            cutoff=time.monotonic()-60
            for k,v in list(limits.items()):
                if not v or v[-1]<cutoff:limits.pop(k,None)
            if len(limits)>4096 and key not in limits:fail("Try later",429)
        a=limits.setdefault(key,deque())
        t=time.monotonic()
        while a and a[0]<t-60:a.popleft()
        if len(a)>=n:fail("تعداد درخواست‌ها زیاد است. یک دقیقه صبر کنید",429)
        a.append(t)

class Form(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)

class Login(BaseModel):
    email:str=Field(min_length=3,max_length=160)
    password:str=Field(min_length=12,max_length=128)
    def address(self):
        a=self.email.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",a):fail("نشانی ایمیل معتبر نیست")
        return a

class Signup(Login):
    invite:str=Field(default="",max_length=128)
    name:str=Field(min_length=1,max_length=90)
class Member(Login):
    role:str=Field(pattern="^(admin|viewer)$")

def session(q,u,res):
    tok=secrets.token_urlsafe(32)
    q.put("sessions",token=digest(tok),user_id=u["id"],expires=iso(now()+dt.timedelta(hours=12)))
    res.set_cookie("__Host-realityproof",tok,max_age=43200,httponly=True,samesite="strict",secure=secure,path="/")
    q.audit(u,"login")
    return {"ok":True}

def create(q,org,email,password,role):
    u=dict(id=uid(),org=org,email=email,role=role,created_at=iso())
    try:q.put("users",**u,password_hash=pw(password))
    except IntegrityError:fail("این ایمیل قبلاً ثبت شده است",409)
    return u

def current(request:Request):
    with tx() as q:
        u=q.one("""select u.id,u.org,u.email,u.role,o.name,o.plan,o.demo,p.max_devices,p.max_users,p.history_days,p.max_jobs,p.max_mb
                   from sessions s join users u on s.user_id=u.id join organizations o on o.id=u.org join plans p on p.name=o.plan
                   where s.token=:t and s.expires>:n""",t=digest(request.cookies.get("__Host-realityproof","")),n=iso())
    if not u:fail("دوباره وارد حساب شوید",401)
    return u

def editor(u=Depends(current)):
    if u["role"]=="viewer":fail("دسترسی فقط برای مشاهده است",403)
    return u
def owner(u=Depends(current)):
    if u["role"]!="owner":fail("فقط مالک سازمان اجازه دارد",403)
    return u
def cutoff(u):return iso(now()-dt.timedelta(days=u['history_days']))

def register(data,res,demo=False):
    with tx(True) as q:
        oid=uid()
        q.put("organizations",id=oid,name=data.name.strip() or "RealityProof",plan="Professional" if demo else os.getenv("RP_PLAN","Free"),demo=int(demo),created_at=iso())
        u=create(q,oid,data.address(),data.password,"owner")
        if demo:
            from live import seed
            seed(q,u)
        return session(q,u,res)

@router.post("/auth/demo")
def demo(res:Response):
    if not demo_on:fail("حساب آزمایشی غیرفعال است",403)
    guard("demo",8)
    return register(Signup(email="demo-"+uid()[:10]+"@example.invalid",password=uid(),name="آزمایشگاه سیمرغ"),res,True)

@router.post("/auth/register")
def signup(data:Signup,res:Response):
    guard("register")
    wanted=os.environ.get("RP_INVITE_HASH","")
    if not wanted or not hmac.compare_digest(digest(data.invite),wanted):
        fail("کد دعوت سازمان معتبر نیست",403)
    return register(data,res)

@router.post("/auth/login")
def login(data:Login,res:Response,request:Request):
    guard("login:" + request.headers.get("x-real-ip","local"),12)
    with tx(True) as q:
        u=q.one("select * from users where email=:e",e=data.address())
        saved=u["password_hash"] if u else "00"*16+":invalid"
        if not hmac.compare_digest(pw(data.password,saved.split(":")[0]),saved) or not u:
            fail("ایمیل یا رمز عبور اشتباه است",401)
        return session(q,u,res)

@router.post("/auth/logout")
def logout(request:Request,res:Response):
    with tx(True) as q:q.run("delete from sessions where token=:t",t=digest(request.cookies.get("__Host-realityproof","")))
    res.delete_cookie("__Host-realityproof",secure=True,httponly=True,samesite="strict")
    return {"ok":True}

@router.get("/auth/me")
def profile(u=Depends(current)):return {**u,"model":engine.cfg}

@router.get("/settings")
def settings(u=Depends(current)):
    with tx() as q:
        users=q.all("select id,email,role from users where org=:o order by created_at",o=u["org"]) if u["role"]=="owner" else []
        audit=q.all("select action,actor,created_at from audit_log where org=:o order by created_at desc limit 20",o=u["org"]) if u["role"]=="owner" else []
        return dict(users=users,audit=audit,plans=q.all("select * from plans order by max_devices"))

class Rename(Form):
    name:str=Field(min_length=1,max_length=90)
@router.patch("/settings")
def rename(data:Rename,u=Depends(owner)):
    with tx(True,u["org"]) as q:
        q.run("update organizations set name=:n where id=:o",n=data.name,o=u["org"])
        q.audit(u,"organization.update")
    return {"ok":True}

@router.post("/users")
def add_member(data:Member,u=Depends(owner)):
    with tx(True,u["org"]) as q:
        if q.one("select count(*) as n from users where org=:o",o=u["org"])["n"]>=u["max_users"]:fail("ظرفیت کاربران پلن تکمیل است")
        user=create(q,u["org"],data.address(),data.password,data.role)
        q.audit(u,"user.add")
        return user

@router.delete("/users/{id}")
def remove(id:str,u=Depends(owner)):
    with tx(True,u["org"]) as q:
        if not q.run("delete from users where org=:o and id=:i and role!='owner'",o=u["org"],i=id).rowcount:fail("کاربر پیدا نشد",404)
        q.audit(u,"user.remove")
    return {"ok":True}

