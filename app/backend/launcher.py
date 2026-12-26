"""Start a single local server, choose a free loopback port, open the browser after startup."""
import os,socket,webbrowser
import uvicorn
from main import app

class LocalServer(uvicorn.Server):
    async def startup(self,sockets=None):
        await super().startup(sockets=sockets)
        if self.started:
            url=f"http://127.0.0.1:{self.config.port}/"
            print("RealityProof is ready at",url,flush=True)
            if os.getenv("RP_OPEN","1")=="1":webbrowser.open(url)

if __name__=="__main__":
    with socket.socket() as sock:
        try:sock.bind(("127.0.0.1",8765))
        except OSError:sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
        conf=uvicorn.Config(app,host="127.0.0.1",port=port,workers=1,access_log=False)
        LocalServer(conf).run(sockets=[sock])

