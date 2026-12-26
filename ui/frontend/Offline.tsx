import React,{useState,useRef,useEffect} from "react"
import {UploadCloud,FileSpreadsheet,FileText,Trash2,ArrowLeft,ChevronLeft,ChevronRight,Download,Check,Play,BrainCircuit,Workflow} from "lucide-react"
import {offline,useGet,request,toast,go,fa,date,Badge,PanelChart,Samples,Export,Form,Modal} from "./core"

export function NewAnalysis({me}:{me:any}){
 const input=useRef<HTMLInputElement>(null)
 const [busy,set]=useState(false),[error,err]=useState(''),[drag,over]=useState(false)
 async function upload(file:File){
    if(!file||busy)return
    if(file.size>me.max_mb*1024**2){err("حجم فایل از سقف پلن بیشتر است");return}
    set(true);err("")
    let body=new FormData();body.append("file",file)
    try{const job=await request("/analyses/upload","POST",body);go("analyses/"+job.id)}
    catch(e){err(e.message)}finally{set(false);if(input.current)input.current.value=""}
 }
 return <div className="grid2">
 <section className="panel"><h2>بارگذاری داده‌های حسگر</h2>
 <p>فایل باید زمان اندازه‌گیری، دما به سانتی‌گراد و رطوبت نسبی به درصد را داشته باشد.</p>
 <input ref={input} type="file" hidden accept=".csv,.txt,.json,.log" onChange={e=>upload(e.target.files?.[0])}/>
 <button className={"drop "+(drag?"drag":"")} onDragOver={e=>{e.preventDefault();over(true)}} onDragLeave={()=>over(false)} onDrop={e=>{e.preventDefault();over(false);upload(e.dataTransfer.files[0])}} onClick={()=>input.current.click()} disabled={busy}>
 <span className="bubble"><UploadCloud size={30}/></span>
 <strong>{busy?"در حال بارگذاری…":"فایل را اینجا رها کنید یا انتخاب کنید"}</strong>
 <span dir="ltr">CSV &nbsp; / &nbsp; JSON &nbsp; / &nbsp; TXT &nbsp; / &nbsp; LOG</span><small>حداکثر {fa(me.max_mb)} مگابایت</small></button>
 {error&&<p className="error">{error}</p>}
 <div className="row"><a className="link" href={offline?.sampleUrl||"/lab.csv"} download><Download size={16}/>دانلود فایل نمونه</a><button className="link" disabled={busy} onClick={async()=>{const r=await fetch(offline?.sampleUrl||'/lab.csv');if(r.ok)upload(new File([await r.blob()],'lab.csv'));else err("نمونه پیدا نشد")}}>استفاده از نمونه <ArrowLeft size={16}/></button></div></section>
 <section className="panel info"><h2>راهنمای ورودی</h2>{["هر فایل باید مربوط به یک حسگر باشد. زمان‌ها را از قدیمی به جدید مرتب کنید.","نام ستون‌ها را بعد از بارگذاری به ویژگی‌های مدل وصل کنید. ساعت بدون منطقهٔ زمانی، UTC در نظر گرفته می‌شود.","فایل‌های متنی باید ستون‌بندی شده باشند. لاگ سیستم‌عامل و ترافیک شبکه پشتیبانی نمی‌شوند."].map((s,i)=><div className="step" key={i}><span>{fa(i+1)}</span><p>{s}</p></div>)}
 <pre dir="ltr">timestamp,temperature,humidity{"\n"}2026-12-25 10:00:00,24.5,40.0{"\n"}2026-12-25 10:01:00,24.6,40.2</pre></section></div>
}

export function Jobs({me,rev,refresh,reports=false,devices=[]}:any){
 const list=useGet('/analyses',rev,4000)
 const [pending,del]=useState<any>()
 const jobs=list?.filter(j=>!reports||j.status==="completed")
 return <div className="stack">
 <section className="panel"><div className="row"><h2>{reports?"گزارش‌های آفلاین":"فایل‌های تحلیل"} <small>({fa(jobs?.length)})</small></h2><small>سهمیهٔ ماهانه {fa(me.max_jobs)} فایل</small></div>
 {!jobs?.length?<div className="empty"><FileSpreadsheet size={32}/>{list?"هنوز گزارشی ثبت نشده است":"در حال دریافت…"}</div>:
 <div className="scroll"><table><thead><tr><th>نام فایل</th><th>بارگذاری</th><th>تعداد نمونه</th><th>وضعیت</th><th>عملیات</th></tr></thead>
 <tbody>{jobs.map(j=><tr key={j.id}><td><button className="link" onClick={()=>go("analyses/"+j.id)}><FileText size={17}/><bdi>{j.file_name}</bdi></button></td><td>{date(j.created_at)}</td><td>{fa(j.total_rows)}</td><td><Badge s={j.status}/></td><td><div className="actions">{reports&&!offline?<Export path={"/analyses/"+j.id}/>:<button className="btn" onClick={()=>go("analyses/"+j.id)}>مشاهده <ChevronLeft size={15}/></button>}{me.role!=="viewer"&&!['queued','processing'].includes(j.status)&&<button className="icon danger" title="حذف فایل و نتیجه" onClick={()=>del(j)}><Trash2 size={16}/></button>}</div></td></tr>)}</tbody></table></div>}
 </section>
 {reports&&<section className="panel"><div className="row"><h2>گزارش دستگاه‌ها</h2><small>حداکثر ۵۰ هزار نمونهٔ اخیر در بازهٔ پلن</small></div>{devices.filter(d=>d.latest).map(d=><div className="line" key={d.id}><bdi>{d.name}</bdi>{offline?<button className="link" onClick={()=>go("devices/"+d.id)}>گزارش دستگاه</button>:<Export path={"/devices/"+d.id}/>}</div>)}{!devices.some(d=>d.latest)&&<p>داده‌ای از حسگرها دریافت نشده است.</p>}</section>}
 {pending&&<Modal title="حذف تحلیل" close={()=>del(null)}><p>فایل <bdi>{pending.file_name}</bdi> و تمام نتایج آن حذف می‌شوند.</p><button className="primary red" onClick={async()=>{try{await request("/analyses/"+pending.id,"DELETE");del(null);refresh();toast("تحلیل حذف شد")}catch(e){toast(e.message,true)}}}>حذف فایل و نتایج</button></Modal>}
 </div>
}

function Mapping({j,refresh,me}:any){
 const [map,set]=useState(j.mapping),[models,choose]=useState(j.models||["xgb","ae"])
 return <div className="grid2">
 <section className="panel"><h2>اتصال ستون‌ها</h2><p>برای هر ویژگی، ستون متناظر فایل را انتخاب کنید.</p>
 {j.error&&<div className="error">{j.error}</div>}
 {Object.entries({timestamp:"زمان اندازه‌گیری",temperature:"دما (°C)",humidity:"رطوبت (%)"}).map(([k,v])=><label key={k} className="mapping">{v}<select dir="ltr" value={map[k]} onChange={e=>set({...map,[k]:e.target.value})}><option value="">انتخاب ستون</option>{j.headers.map(h=><option key={h}>{h}</option>)}</select></label>)}
 </section><section className="panel"><h2>انتخاب مدل</h2>
 <Form submit="شروع تحلیل" on={async()=>{await request('/analyses/'+j.id+'/run','POST',{mapping:map,models});refresh()}}>
 {[["xgb",me.model.backend==="xgboost"?"XGBoost":"XGBoost · NumPy","طبقه‌بندی نظارت‌شده"],["ae","MLP Autoencoder","شناسایی ناهنجاری با خطای بازسازی"]].map(([k,title,desc],i)=><label className="model" key={k}>
 <input type="checkbox" checked={models.includes(k)} onChange={e=>choose(e.target.checked?[...models,k]:models.filter(t=>t!==k))}/>
 {i?<BrainCircuit/>:<Workflow/>}<span><b dir="ltr">{title}</b><small>{desc}</small></span></label>)}
 <small>نسخهٔ آزمایشی با طبقهٔ انحراف مصنوعی. اطمینان مدل معادل احتمال حمله نیست.</small>
 </Form></section></div>
}
export function Analysis({id,me,rev,refresh}:any){
 const [poll,set]=useState(1200)
 const path="/analyses/"+id
 const j=useGet(path,rev,poll)
 const [offset,page]=useState(0),[filter,flag]=useState(true)
 const s=j?.summary
 const rows=useGet(s?path+"/results?offset="+offset+"&flagged="+filter+"&limit=25":"",rev)
 useEffect(()=>{set(j&&["completed","uploaded","failed"].includes(j.status)?0:1200)},[j?.status])
 if(!j)return <div className="empty">دریافت وضعیت…</div>
 const max=filter?s?.flagged:s?.total
 return <div className="stack">
 <div className="row"><div className="actions"><button className="icon" title="بازگشت" onClick={()=>go("analyses")}><ChevronRight/></button><h2><bdi>{j.file_name}</bdi></h2><Badge s={j.status}/></div>{s&&<Export path={path}/>}</div>
 {["uploaded","failed"].includes(j.status)?(me.role==="viewer"?<p>تحلیل هنوز اجرا نشده است.</p>:<Mapping j={j} refresh={refresh} me={me}/>):!s?<section className="panel empty"><div className="spinner"/>پردازش {fa(j.total_rows)} نمونه در پس‌زمینه</section>:<>
 <div className="stats">{[["کل نمونه‌ها",fa(s.total)],["نمونه‌های مشکوک",fa(s.flagged)],["درصد مشکوک",fa(s.percent)+"٪"],["بازه‌های مشکوک",fa(s.intervals)]].map(([k,v])=><div className="panel stat" key={k}><small>{k}</small><strong>{v}</strong></div>)}</div>
 <div className="grid2"><PanelChart data={s.series}/><section className="panel info"><h2>خروجی مدل‌ها</h2><small dir="ltr">{s.model.version}</small>
 {j.models.includes("xgb")&&<><h3>طبقه‌بندی نظارت‌شده</h3>{Object.keys(s.classes).map(k=><div className="line" key={k}>{k==='normal'?'عادی':'انحراف'} · {fa(s.classes[k])} نمونه<small>میانگین اطمینان {fa(s.confidence[k]*100)}٪</small></div>)}</>}
 {s.threshold!=null&&<><h3>خودرمزگذار MLP</h3><p>{fa(s.anomalies)} ناهنجاری با آستانهٔ <bdi>{s.threshold.toFixed(5)}</bdi></p></>}</section></div>
 {s.threshold!=null&&<PanelChart data={s.series} error/>}
 <section className="panel"><div className="row"><h2>نتایج ردیف‌ها</h2><select value={String(filter)} onChange={e=>{flag(e.target.value==="true");page(0)}}><option value="true">فقط مشکوک</option><option value="false">همهٔ نمونه‌ها</option></select></div>
 <Samples data={rows}/><div className="row pager"><button className="btn" disabled={!offset} onClick={()=>page(offset-25)}>قبلی</button><small>{fa(Math.min(offset+1,max))} تا {fa(Math.min(offset+25,max))} از {fa(max)}</small><button className="btn" disabled={offset+25>=max} onClick={()=>page(offset+25)}>بعدی</button></div></section>
 {!!s.intervals&&<section className="panel"><h2>بازه‌های مشکوک <small>تا ۲۰۰ بازهٔ اول</small></h2><div className="scrolly">{s.ranges.map((r,i)=><div key={i} className="line"><bdi>{date(r.start)} تا {date(r.end)}</bdi><small>{fa(r.count)} نمونه</small></div>)}</div></section>}
 </>}</div>
}

