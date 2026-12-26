import os,threading
from contextlib import asynccontextmanager
from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
import uvicorn
import db,auth,live,jobs
from html.parser import HTMLParser
import base64,hashlib
class ScriptHashes(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.in_script=False
        self.hashes=set()
    def handle_starttag(self,tag,attrs):
        self.in_script=tag=="script" and "src" not in dict(attrs)
    def handle_endtag(self,tag):
        if tag=="script":self.in_script=False
    def handle_data(self,data):
        if self.in_script:
            self.hashes.add("'sha256-"+base64.b64encode(hashlib.sha256(data.encode()).digest()).decode()+"'")
parser=ScriptHashes()
parser.feed((db.BASE/"public"/"index.html").read_text(encoding="utf8"))
policy="default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; img-src 'self' data: blob:; font-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' "+" ".join(sorted(parser.hashes))

@asynccontextmanager
async def lifespan(app):
    db.setup()
    jobs.stop.clear()
    w=threading.Thread(target=jobs.worker,name="analysis-worker",daemon=True)
    w.start()
    yield
    jobs.stop.set();jobs.wake.set();w.join(5)

app=FastAPI(title="SensoTrust",version="1.0",lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=os.getenv("RP_HOSTS","127.0.0.1,localhost,testserver").split(","))
@app.middleware("http")
async def protect(r:Request,next_handler):
    if r.method not in ("GET","HEAD","OPTIONS"):
        origin=r.headers.get("origin")
        allowed=("https://" if auth.secure else "http://")+r.headers.get("host","")
        if origin and origin!=allowed:return JSONResponse({"detail":"درخواست خارج از سایت"},403)
        if r.headers.get("sec-fetch-site")=="cross-site":return JSONResponse({"detail":"درخواست خارج از سایت"},403)
        limit=25*1024**2 if r.url.path.endswith("/analyses/upload") else 65536
        n=r.headers.get("content-length","0")
        if "transfer-encoding" in r.headers or not n.isdecimal() or int(n)>limit:return JSONResponse({"detail":"اندازهٔ درخواست نامعتبر است"},413)
    res=await next_handler(r)
    res.headers["X-Content-Type-Options"]="nosniff"
    res.headers["X-Frame-Options"]="DENY"
    res.headers["Referrer-Policy"]="no-referrer"
    res.headers["Content-Security-Policy"]=policy
    if r.url.path.startswith("/api/"):res.headers["Cache-Control"]="no-store"
    return res

@app.exception_handler(RequestValidationError)
async def invalid(request,exc):
    field=str(exc.errors()[0]["loc"][-1])
    return JSONResponse({"detail":"ورودی نامعتبر است • "+field},422)

@app.get("/api/v1/health")
def health():return {"app":"SensoTrust","ready":True,"demo":auth.demo_on}

for r in (auth.router,live.router,jobs.router):app.include_router(r)
app.mount("/",StaticFiles(directory=db.BASE/"public",html=True),name="ui")
if __name__=="__main__":
    uvicorn.run(app,host=os.getenv("RP_BIND","127.0.0.1"),port=int(os.getenv("RP_PORT","8765")),access_log=False)

