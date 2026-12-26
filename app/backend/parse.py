import csv,json,math,datetime as dt,time
from pathlib import Path
from db import iso,UTC
csv.field_size_limit(8192)
KEYS=("timestamp","temperature","humidity")
ALIASES=(("time","date","datetime","ts","زمان"),("temp","t","temp_c","temperature_c","دما"),("rh","hum","humidity_percent","h","رطوبت"))

def guess(headers):
    idx={s.lower().strip():s for s in headers}
    return {k:next((idx[s] for s in (k,*alts) if s in idx),"") for k,alts in zip(KEYS,ALIASES)}

def stamp(v):
    s=str(v).strip()
    if len(s)<16 or s[10] not in ('T',' '):raise ValueError("زمان باید شامل تاریخ و ساعت باشد")
    try:
        t=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
        return iso(t if t.tzinfo else t.replace(tzinfo=UTC))
    except (ValueError,OverflowError):raise ValueError("زمان نامعتبر است. نمونهٔ صحیح 2026-12-25T10:00:00Z")

def pairs(data):
    obj={}
    for k,v in data:
        if k in obj: raise ValueError("کلید تکراری در JSON")
        obj[k]=v
    return obj

def jsonlines(f):
    # Incremental JSON array or newline-delimited flat objects.
    first=""
    for line in f:
        first=line.strip()
        if first:break
    if first.startswith('{'):
        yield json.loads(first,object_pairs_hook=pairs)
        for line in f:
            if line.strip():yield json.loads(line,object_pairs_hook=pairs)
        return
    if not first.startswith('['):raise ValueError("JSON باید آرایه‌ای از ردیف‌ها یا یک شیء در هر خط باشد")
    f.seek(0)
    buf=""
    def more():
        nonlocal buf
        part=f.read(32768)
        buf+=part
        return bool(part)
    def trim():
        nonlocal buf
        while not buf.strip() and more():pass
        buf=buf.lstrip()
    dec=json.JSONDecoder(object_pairs_hook=pairs)
    trim()
    buf=buf[1:]
    trim()
    while not buf.startswith("]"):
        while True:
            try: item,end=dec.raw_decode(buf);break
            except json.JSONDecodeError:
                if len(buf)>65536 or not more():raise ValueError("ساختار JSON یا اندازهٔ ردیف معتبر نیست")
        yield item
        buf=buf[end:]
        trim()
        if buf.startswith("]"):break
        if not buf.startswith(","):raise ValueError("بین ردیف‌ها ویرگول لازم است")
        buf=buf[1:]
        trim()
        if buf.startswith("]"):raise ValueError("ویرگول اضافی در JSON")
    if buf[1:].strip() or f.read().strip():raise ValueError("محتوای اضافی پس از آرایه")

def headers_ok(keys):
    if not 3<=len(keys)<=64 or len({k.lower() for k in keys})!=len(keys) or any(not k.strip() or len(k)>100 for k in keys):
        raise ValueError("سرستون‌ها باید یکتا و شامل دست‌کم سه ستون زمان، دما و رطوبت باشند")

def raw(path,ext):
    try:
        with Path(path).open("r",encoding="utf-8-sig",newline="") as f:
            preview=f.read(4096)
            if not preview.strip() or any(ord(s)<32 and s not in "\r\n\t" for s in preview):
                raise ValueError("فایل خالی است یا محتوای متنی ندارد")
            f.seek(0)
            if ext=="json" or (ext in ("log","txt") and preview.lstrip()[0] in "[{"):
                keys=None
                for row in jsonlines(f):
                    if not isinstance(row,dict) or any(isinstance(v,(list,dict)) for v in row.values()):raise ValueError("ردیف‌های JSON باید اشیای ساده باشند")
                    if keys is None:keys=list(row);headers_ok(keys)
                    if row.keys()!=set(keys):raise ValueError("کلیدهای ردیف‌ها یکسان نیستند")
                    yield row
            else:
                first=preview.splitlines()[0]
                sep=max(",;\t|",key=first.count)
                rows=csv.reader(f,delimiter=sep,strict=True)
                keys=[k.strip() for k in next(rows,[])]
                headers_ok(keys)
                for i,row in enumerate(rows,1):
                    if not row:continue
                    if len(row)!=len(keys):raise ValueError(f"تعداد ستون‌های ردیف {i} درست نیست")
                    yield dict(zip(keys,row))
    except (UnicodeError,csv.Error,json.JSONDecodeError,RecursionError):
        raise ValueError("قالب یا کدگذاری فایل نامعتبر است. از UTF-8 و ستون‌های منظم استفاده کنید")

def value(v):
    if isinstance(v,bool):raise ValueError("مقدار عددی لازم است")
    try:n=float(v)
    except (TypeError,ValueError,OverflowError):raise ValueError("دما و رطوبت باید عدد باشند")
    if not math.isfinite(n) or abs(n)>1e6:raise ValueError("مقدار خارج از محدودهٔ پردازش است")
    return n

def rows(path,ext,m):
    start=time.monotonic()
    pending=None
    previous=None
    device=None
    for i,row in enumerate(raw(path,ext),1):
        if i>400000 or time.monotonic()-start>180:raise ValueError("محدودیت تعداد ردیف یا زمان پردازش رد شد")
        try:
            ident=str(row.get("device_id",row.get("device_ip","")))
            if device is None:device=ident
            if ident!=device:raise ValueError("در هر فایل تنها یک حسگر مجاز است")
            ts=stamp(row[m["timestamp"]])
            data={k:value(row[m[k]]) for k in KEYS[1:] if row[m[k]] is not None and str(row[m[k]]).strip()}
            if not data:raise ValueError("دما و رطوبت خالی است")
            first=i
            if pending:
                first,old,parts=pending
                if old!=ts or parts.keys() & data.keys():raise ValueError(f"مقدار ردیف {first} ناقص است")
                data.update(parts)
                pending=None
            if previous and ts<=previous:raise ValueError("زمان تکراری یا نامرتب است")
            if len(data)!=2:
                pending=(i,ts,data);continue
            previous=ts
            yield {"row_number":first,"timestamp":ts,**data}
        except (KeyError,ValueError) as e:raise ValueError(f"ردیف {i}، {e}") from e
    if pending:raise ValueError(f"ردیف {pending[0]} ناقص است")
    if previous is None:raise ValueError("فایل نمونه‌ای برای تحلیل ندارد")

