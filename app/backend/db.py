import os,secrets,datetime as dt,json,hashlib
from pathlib import Path
from sqlalchemy import create_engine,event,text
from contextlib import contextmanager

BASE=Path(__file__).resolve().parents[1]
DATA=Path(os.getenv("RP_DATA",BASE/"data")).resolve()
DATA.mkdir(exist_ok=True,parents=True)
DB=create_engine(os.getenv("DATABASE_URL",f"sqlite:///{DATA/'realityproof.sqlite3'}"),pool_pre_ping=True)
PG=DB.dialect.name=="postgresql"
UTC=dt.timezone.utc

def now(): return dt.datetime.now(UTC)
def iso(t=None): return (t or now()).astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00","Z")
def uid(): return secrets.token_hex(16)
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def dump(x): return json.dumps(x,ensure_ascii=False,separators=(",",":"),allow_nan=False)
def pw(s,salt=None):
    salt=salt or secrets.token_hex(16)
    return salt+":"+hashlib.scrypt(s.encode(),salt=bytes.fromhex(salt),n=2**15,r=8,p=2,maxmem=64*1024**2).hex()

if not PG:
    @event.listens_for(DB,"connect")
    def pragma(c,_):
        c.execute("pragma busy_timeout=15000")
        c.execute("pragma journal_mode=WAL")
        c.execute("pragma foreign_keys=ON")

class Tx:
    def __init__(self,c): self.c=c
    def run(self,sql,**kw): return self.c.execute(text(sql),kw)
    def all(self,sql,**kw): return [dict(r) for r in self.run(sql,**kw).mappings()]
    def one(self,sql,**kw):
        r=self.run(sql,**kw).mappings().first()
        return dict(r) if r else None
    def put(self,table,**row):
        keys=list(row)
        self.run(f"insert into {table} ({','.join(keys)}) values ({','.join(':'+k for k in keys)})",**row)
    def many(self,table,rows):
        if not rows:return
        keys=list(rows[0])
        self.c.execute(text(f"insert into {table} ({','.join(keys)}) values ({','.join(':'+k for k in keys)})"),rows)
    def audit(self,u,action):
        self.put("audit_log",id=uid(),org=u['org'],actor=u['email'],action=action,created_at=iso())

@contextmanager
def tx(write=False,org=None):
    with DB.begin() as conn:
        if write and not PG: conn.exec_driver_sql("BEGIN IMMEDIATE")
        q=Tx(conn)
        if write and org and PG:q.one("select id from organizations where id=:o for update",o=org)
        yield q

PLANS=[
    ("Free",1,1,1,3,2),("Starter",5,2,7,20,5),
    ("Professional",25,10,90,100,12),("Enterprise",100,50,365,500,24)
]

def setup():
    stamp="timestamptz" if PG else "text"
    with tx(True) as q:
        for sql in f"""
        create table if not exists plans (name text primary key,max_devices int,max_users int,history_days int,max_jobs int,max_mb int);
        create table if not exists organizations (id text primary key,name text,plan text references plans(name),created_at text,demo int default 0);
        create table if not exists users (id text primary key,org text references organizations(id),email text unique,password_hash text,role text,created_at text);
        create table if not exists sessions (token text primary key,user_id text references users(id) on delete cascade,expires text);
        create table if not exists devices (id text primary key,org text references organizations(id),name text,kind text,location text,sensor_count int default 1,connection_mode text default 'https',key_hash text,active int,created_at text,last_seen text,last_sequence bigint,last_time text,latest text);
        create table if not exists sensor_readings (id text,org text,device_id text,timestamp text,received_at {stamp} not null,temperature double precision,humidity double precision,sequence bigint,raw text,primary key(id,received_at));
        create index if not exists r_time on sensor_readings(org,device_id,received_at desc);
        create table if not exists model_predictions (id text primary key,org text,device_id text,reading_id text,created_at text,final_status text,model_version text,result text);
        create index if not exists p_read on model_predictions(org,reading_id);
        create index if not exists p_device on model_predictions(org,device_id,created_at desc);
        create table if not exists alerts (id text primary key,org text,device_id text,prediction_id text,severity text,message text,ack int default 0,created_at text);
        create index if not exists a_time on alerts(org,created_at desc);
        create table if not exists analysis_jobs (id text primary key,org text,file_name text,file_path text,file_format text,status text,headers text,mapping text,models text,total_rows int default 0,summary text,error text,created_at text,completed_at text);
        create index if not exists j_time on analysis_jobs(org,created_at desc);
        create table if not exists analysis_results (analysis_id text references analysis_jobs(id) on delete cascade,org text,row_number int,timestamp text,final_status text,result text,primary key(analysis_id,row_number));
        create index if not exists j_results on analysis_results(org,analysis_id,final_status);
        create table if not exists audit_log (id text primary key,org text,actor text,action text,created_at text);
        create index if not exists audit_time on audit_log(org,created_at desc);
        """.split(";"):
            if sql.strip():q.run(sql)
        if PG:
            q.run("alter table devices add column if not exists sensor_count int default 1")
            q.run("alter table devices add column if not exists connection_mode text default 'https'")
        else:
            cols={r['name'] for r in q.all('pragma table_info(devices)')}
            if 'sensor_count' not in cols:q.run('alter table devices add column sensor_count int default 1')
            if 'connection_mode' not in cols:q.run("alter table devices add column connection_mode text default 'https'")
        q.run("update devices set kind='DHT22' where kind='ESP32 · DHT22'")
        if PG:
            # TimescaleDB is installed separately by the database owner.
            q.run("select create_hypertable('sensor_readings','received_at',if_not_exists=>true)")
        for name,d,u,h,j,m in PLANS:
            q.run("insert into plans values (:n,:d,:u,:h,:j,:m) on conflict(name) do nothing",n=name,d=d,u=u,h=h,j=j,m=m)
        q.run("update analysis_jobs set status='queued',total_rows=0 where status='processing'")
        q.run("delete from sessions where expires<:n",n=iso())

