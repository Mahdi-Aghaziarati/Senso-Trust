"""Send simulated ESP32 readings. Prompts for a key without saving it."""
import datetime as dt,getpass,json,urllib.request,time,argparse
p=argparse.ArgumentParser()
p.add_argument("id")
p.add_argument("--start",type=int,default=1)
p.add_argument("--port",type=int,default=8765)
a=p.parse_args()
key=getpass.getpass("Device key: ")
for seq,temp in enumerate([24.5,24.6,35.8,24.3],a.start):
    body=dict(device_id=a.id,timestamp=dt.datetime.now(dt.timezone.utc).isoformat(),temperature=temp,humidity=41.1,sequence=seq)
    req=urllib.request.Request(f"http://127.0.0.1:{a.port}/api/v1/telemetry",data=json.dumps(body).encode(),
        headers={"Content-Type":"application/json","X-Device-Key":key})
    with urllib.request.urlopen(req,timeout=8) as r:print(seq,json.load(r)["final_status"])
    time.sleep(4)

