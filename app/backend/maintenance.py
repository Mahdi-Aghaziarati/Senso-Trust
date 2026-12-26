"""Local operator actions, outside of public API."""
import argparse,sqlite3,zipfile,tempfile
from pathlib import Path
from db import tx,PG,PLANS,iso,DATA,DB
p=argparse.ArgumentParser()
sub=p.add_subparsers(dest="action",required=True)
update=sub.add_parser("plan")
update.add_argument("owner_email")
update.add_argument("name",choices=[x[0] for x in PLANS])
sub.add_parser("backup")
args=p.parse_args()
if args.action=="plan":
    with tx(True) as q:
        u=q.one("select org,email from users where role='owner' and email=:e",e=args.owner_email.strip().lower())
        if not u:raise SystemExit("Owner not found")
        q.run("update organizations set plan=:p where id=:o",p=args.name,o=u["org"])
        q.audit(u,"plan.update."+args.name)
elif args.action=="backup":
    if PG:raise SystemExit("Use pg_dump and snapshot the uploads volume while API is stopped.")
    source=Path(DB.url.database)
    if not source.exists():raise SystemExit("Start the app first")
    name=DATA/("realityproof-"+iso().replace(":","-")+".zip")
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)/source.name
        original=sqlite3.connect(source)
        copy=sqlite3.connect(dest)
        try:original.backup(copy)
        finally:original.close();copy.close()
        with zipfile.ZipFile(name,"x",zipfile.ZIP_DEFLATED) as z:
            z.write(dest,dest.name)
            for f in (DATA/"uploads").rglob("*.data"):z.write(f,f.relative_to(DATA))
    print(name)

