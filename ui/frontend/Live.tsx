import React,{useState} from "react"
import {MonitorSmartphone,RadioTower,Activity,ShieldAlert,ArrowLeft,ChevronLeft,Plus,KeyRound,Trash2,Power,SquarePen,CircleCheck,TriangleAlert,Wifi,WifiOff,Check,RotateCcw,Layers,Microchip,ChartNoAxesCombined} from "lucide-react"
import {offline,go,request,useGet,Form,Field,Modal,Copy,toast,fa,date,Badge,colors,names,reason,PanelChart,Samples,Export,api} from "./core"

export function Manage({task,close,refresh}:any){
 const [key,show]=useState<any>()
 const {mode,d}=task
 const destructive=mode==="delete"
 const titles={add:"افزودن دستگاه",edit:"ویرایش دستگاه",delete:"حذف دستگاه",rotate:"تعویض کلید",active:d?.active?"لغو دسترسی دستگاه":"فعال‌سازی دستگاه",reset_sequence:"بازنشانی شمارنده"}
 return <Modal title={key?"اتصال دستگاه":titles[mode]} close={close}>
 {key?<><p>کلید را در محل امن نگه دارید. این کلید فقط همین یک بار نمایش داده می‌شود.</p><small>شناسهٔ دستگاه</small><Copy value={key.id}/><small dir="ltr">کلید دستگاه</small><Copy value={key.api_key}/>{key.connection_mode!=="mqtt"?<><small>نشانی ارسال داده با HTTPS POST</small><Copy value={location.origin+api+"/telemetry"}/></>:<><small>اتصال MQTT با TLS</small><Copy value={"mqtts://"+location.hostname+":8883"}/><small>موضوع انتشار MQTT</small><Copy value={"sensotrust/v1/"+key.id+"/telemetry"}/><small>نمونهٔ پیام MQTT</small><Copy value={JSON.stringify({device_id:key.id,api_key:key.api_key,timestamp:new Date().toISOString(),temperature:23.5,humidity:45,sequence:1})}/><p>برای MQTT نام کاربری و رمز بروکر را از مدیر سامانه بگیرید. دستگاه باید گواهی TLS سرور را اعتبارسنجی کند. شمارهٔ sequence را برای هر پیام افزایش دهید.</p></>}<button className="primary" onClick={()=>{close();go("devices/"+key.id)}}>مشاهدهٔ دستگاه</button></>:<Form submit={mode==="edit"?"ذخیرهٔ تغییرات":titles[mode]} on={async values=>{
 let body=mode==="edit"||mode==="add"?values:{[mode]:mode==="active"?!d.active:true}
 let r=await request(d?"/devices/"+d.id:"/devices",destructive?"DELETE":d?"PATCH":"POST",destructive?undefined:body)
 refresh()
 if(r.api_key)show(r)
 else {close();toast("تغییرات ثبت شد");if(destructive)go("devices")}
 }}>
 {["add","edit"].includes(mode)?<><Field name="name" label="نام دستگاه" defaultValue={d?.name} maxLength={70} placeholder="Lab-01"/>
 <Field name="location" label="محل نصب" required={false} defaultValue={d?.location} maxLength={70} placeholder="آزمایشگاه"/>
 <label>نوع حسگر<select name="kind" defaultValue={d?.kind||"DHT22"}>
 <optgroup label="دما و رطوبت"><option value="DHT22">DHT22</option>{["DHT11","SHT10","SHT11","SHT20","SHT21","SHT31","SHT35","AHT10","AHT20","AM2301","BME280","BME680"].map(x=><option key={x} value={x} disabled>{x} · به‌زودی</option>)}</optgroup>
 <optgroup label="دما"><option value="DS18B20" disabled>DS18B20 · به‌زودی</option>{["LM35","TMP36","MCP9808","MAX31855"].map(x=><option key={x} value={x} disabled>{x} · به‌زودی</option>)}</optgroup>
 <optgroup label="گاز و کیفیت هوا">{["MQ-2","MQ-7","MQ-9","CCS811","SGP30","MH-Z19B","PMS5003"].map(x=><option key={x} value={x} disabled>{x} · به‌زودی</option>)}</optgroup>
 <optgroup label="نور، حرکت و محیط">{["BH1750","TSL2561","HC-SR501","MPU6050","BMP280","رطوبت خاک خازنی"].map(x=><option key={x} value={x} disabled>{x} · به‌زودی</option>)}</optgroup>
 </select></label>
 <label>تعداد حسگر<select name="sensor_count" defaultValue={d?.sensor_count||1}><option value="1">۱ حسگر</option>{[2,4,8,16].map(n=><option key={n} value={n} disabled>{fa(n)} حسگر · به‌زودی</option>)}</select></label>
 <label>روش اتصال<select name="connection_mode" defaultValue={d?.connection_mode||"https"}><option value="https">HTTPS POST</option><option value="mqtt">MQTT با TLS</option>{["WebSocket","CoAP","LoRaWAN","Modbus TCP","Bluetooth LE","Zigbee"].map(x=><option key={x} value={x} disabled>{x} · به‌زودی</option>)}</select></label></>:<p>{destructive?"همهٔ داده‌ها و هشدارهای این دستگاه حذف می‌شوند.":mode==="rotate"?"کلید قبلی بلافاصله لغو می‌شود.":mode==="reset_sequence"?"از پیام بعدی شمارنده می‌تواند دوباره از صفر شروع شود.":d.active?"ارسال داده برای دستگاه متوقف می‌شود.":"دستگاه با همان کلید اجازهٔ ارسال خواهد داشت."}</p>}
 </Form>}</Modal>
}

export function Devices({devices,short=false}:any){
 return <section className="panel"><div className="row"><h2>{short?"آخرین وضعیت دستگاه‌ها":"دستگاه‌های سازمان"}</h2>{short&&<button className="link" onClick={()=>go("devices")}>همهٔ دستگاه‌ها <ChevronLeft size={16}/></button>}</div>
 {!devices.length?<div className="empty"><Microchip size={28}/>هنوز دستگاهی اضافه نشده است</div>:<div className="scroll"><table><thead><tr><th>دستگاه</th><th>دما</th><th>رطوبت</th>{!short&&<><th>نوع</th><th>آخرین دریافت</th></>}<th>وضعیت</th><th/></tr></thead><tbody>{devices.slice(0,short?5:undefined).map(d=><tr key={d.id} onClick={()=>go("devices/"+d.id)} className="click">
 <td><div className="device"><span className={"chip "+(d.online?"good":"")}>{d.online?<Wifi/>:<WifiOff/>}</span><div><bdi>{d.name}</bdi><small>{d.location||"—"}</small></div></div></td>
 <td dir="ltr">{d.latest?fa(d.latest.temperature)+' °C':'—'}</td><td>{d.latest?fa(d.latest.humidity)+'٪':'—'}</td>
 {!short&&<><td><bdi>{d.kind}</bdi></td><td>{date(d.last_seen)}</td></>}<td><Badge s={!d.active?"disabled":!d.online?"offline":d.latest?.final_status}/></td><td><button className="bare" title="جزئیات"><ChevronLeft size={17}/></button></td></tr>)}</tbody></table></div>}</section>
}

export function Alerts({me,id="",rev,refresh,short=false}:any){
 const [filter,set]=useState(short),[page,offset]=useState(0)
 const rows=useGet("/alerts?active="+filter+"&device_id="+id+"&offset="+page,rev,10000)
 async function ack(a){try{await request("/alerts/"+a.id,"PATCH");refresh();toast("هشدار تأیید شد")}catch(e){toast(e.message,true)}}
 return <section className="panel"><div className="row"><h2>{short?"هشدارهای فعال":id?"هشدارهای دستگاه":"رخدادهای امنیتی"}</h2>
 {short?<button className="link" onClick={()=>go("alerts")}>مشاهدهٔ همه <ChevronLeft size={15}/></button>:<select value={String(filter)} onChange={e=>{set(e.target.value==="true");offset(0)}}><option value="false">همه</option><option value="true">فعال</option></select>}</div>
 {!rows?.length?<div className="empty"><CircleCheck size={27}/>{rows?"هشداری در این بخش نیست":"در حال دریافت…"}</div>:<div className={short?"":"scrolly"}>{rows.slice(0,short?3:undefined).map(a=><div className="alert" key={a.id}>
 <span className={"chip "+a.severity}><TriangleAlert/></span><div className="grow"><div className="row"><button className="bare bold" onClick={()=>go("devices/"+a.device_id)}><bdi>{a.name}</bdi></button><small>{date(a.created_at)}</small></div>
 <p>{reason(a.message)}</p>{!short&&<div className="row"><div className="actions"><Badge s={a.severity}/><small dir="ltr">{a.result.temperature} °C &nbsp;·&nbsp; {a.result.humidity} %</small></div>{a.ack?<small>تأیید شده</small>:me.role!=="viewer"&&<button className="link" onClick={()=>ack(a)}><Check size={15}/> تأیید هشدار</button>}</div>}</div></div>)}</div>}
 {!short&&(page>0||rows?.length===100)&&<div className="row"><button className="btn" onClick={()=>offset(page-100)} disabled={!page}>قبلی</button><button className="btn" onClick={()=>offset(page+100)} disabled={rows?.length!==100}>بعدی</button></div>}</section>
}
function Distribution({counts,total}:any){
 let acc=0
 const parts=Object.entries(colors).map(([s,c])=>{
    const prev=acc;acc+=total?(counts[s]||0)/total*360:0
    return c+' '+prev+'deg '+acc+'deg'
 })
 return <section className="panel dist"><div className="row"><h2>نتیجهٔ پایش</h2><small>۲۴ ساعت</small></div>
 <div className="ring" style={{background:total?'conic-gradient('+parts.join(',')+')':'#2b3246'}}><div><strong>{total?fa(100*(counts.normal||0)/total)+'٪':"—"}</strong><small>دادهٔ عادی</small></div></div>
 <div className="legend">{Object.entries(colors).map(([s,c])=><div key={s}><i style={{background:c}}/>{names[s]}<b>{fa(counts[s])}</b></div>)}</div>
 </section>
}
function Readings({id,rev,detail=false,ds,choose,me,refresh}:any){
 const [hours,set]=useState(24),[limit,more]=useState(500)
 const data=useGet(id?"/devices/"+id+"/predictions?hours="+hours+"&limit="+limit:"",rev,10000)
 const recent=data?.[data.length-1]
 return <>
 <PanelChart data={data} title="تغییرات دما و رطوبت" tools={<div className="actions">
 {choose&&<select aria-label="حسگر" value={id} onChange={e=>choose(e.target.value)}>{ds.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select>}
 <select aria-label="بازه" value={hours} onChange={e=>set(+e.target.value)}>{[1,6,24,168,720].filter(x=>x<=me.history_days*24).map(n=><option key={n} value={n}>{n>24?fa(n/24)+" روز":fa(n)+" ساعت"}</option>)}</select></div>}/>
 {detail&&data&&!recent&&<section className="panel empty">برای این بازه نمونه‌ای وجود ندارد</section>}{detail&&recent&&<>
 <section className="panel result"><h2>آخرین پیش‌بینی</h2><div className="line"><bdi>{recent.model_version}</bdi><Badge s={recent.final_status}/></div>
 <h3 dir="ltr">{me.model.backend==="xgboost"?"XGBoost":"XGBoost · NumPy"}</h3>
 {Object.entries(recent.xgboost_probabilities).map(([k,v]:[string,number])=><div key={k} className="barwrap"><div className="row">{k==="normal"?"عادی":"انحراف"}<b>{fa(v*100)}٪</b></div><div className="bar"><i style={{width:v*100+'%'}}/></div></div>)}
 <h3>نتیجهٔ بررسی</h3><p>{reason(recent.reasons)}</p>{recent.xgboost_class==="deviation"&&!recent.reasons.includes("classifier")&&<small>اطمینان کلاس انحراف به حد هشدار نرسیده است. </small>}<small>اطمینان مدل به معنی احتمال قطعی حمله نیست.</small>
 </section>
 <PanelChart data={data} error/>
 <Alerts {...{me,id,rev,refresh}}/>
 <section className="panel wide"><div className="row"><h2>تاریخچهٔ اندازه‌گیری‌ها</h2><small>جدیدترین نمونه در ابتدا</small></div><div className="scrolly"><Samples data={[...data].reverse()}/></div>
 {data.length===limit&&limit<5000&&<button className="link" onClick={()=>more(Math.min(limit+500,5000))}>نمایش بیشتر</button>}</section></>}
 </>
}

export function Detail({id,devices,manage,me,rev,refresh}:any){
 const d=devices.find(x=>x.id===id)
 if(!d)return <div className="empty">دستگاه در دسترس نیست</div>
 return <div className="stack"><section className="panel"><div className="row"><div className="actions"><h2><bdi>{d.name}</bdi></h2><Badge s={!d.active?"disabled":d.online?"online":"offline"}/><small><bdi>{d.kind}</bdi> · {fa(d.sensor_count||1)} حسگر · {d.connection_mode==="mqtt"?"MQTT":"HTTPS"} · {d.location}</small></div>{d.latest&&<Export path={"/devices/"+id}/>}</div>
 <Copy value={id}/><div className="row"><small>آخرین دریافت {date(d.last_seen)} · شمارنده {d.last_sequence??'—'}</small>
 {me.role!=="viewer"&&!offline&&<div className="actions">{[[SquarePen,"edit","ویرایش"],[KeyRound,"rotate","تعویض کلید"],[RotateCcw,"reset_sequence","شمارنده"],[Power,"active",d.active?"غیرفعال":"فعال"],[Trash2,"delete","حذف"]].map(([Icon,k,t]:any)=><button key={k} className={"btn "+(k==="delete"?"danger":"")} onClick={()=>manage({mode:k,d})}><Icon size={15}/>{t}</button>)}</div>}</div></section>
 <div className="mainGrid"><Readings {...{id,rev,me,refresh}} detail/></div></div>
}

export function Home(props:any){
 const {summary:s,devices:ds,rev,me}=props,[selected,choose]=useState("")
 const id=ds.find(d=>d.id===selected)?.id||ds[0]?.id
 const total=(Object.values(s.counts) as number[]).reduce((a,b)=>a+b,0)
 return <div className="stack">
 <div className="stats">
 {[[Microchip,"دستگاه‌های ثبت‌شده",s.registered,"purple","devices"],[RadioTower,"دستگاه‌های آنلاین",s.online,"teal","devices"],[ShieldAlert,"هشدارهای فعال",s.active_alerts,"rose","alerts"],[ChartNoAxesCombined,"نمونه‌های ۲۴ ساعت",total,"blue",id?"devices/"+id:"devices"]].map(([Icon,title,value,c,route]:any)=><button key={title} className="panel stat" onClick={()=>go(route)}><span className={"statIcon "+c}><Icon size={23}/></span><div><small>{title}</small><strong>{fa(value)}</strong></div></button>)}
 </div>
 {ds.length?<><div className="mainGrid"><Readings {...{id,rev,ds,choose,me}}/><Distribution counts={s.counts} total={total}/></div>
 <div className="mainGrid"><Devices devices={ds} short/><Alerts {...props} short/></div></>:<div className="grid2">{[[RadioTower,"پایش زنده","حسگر خود را ثبت کنید و با کلید اختصاصی آن داده بفرستید.","افزودن دستگاه",()=>props.manage({mode:"add"})],[Layers,"تحلیل آفلاین","با یک فایل دما و رطوبت، حتی بدون اتصال حسگر شروع کنید.","تحلیل جدید",()=>go("new")]].map(([Icon,title,caption,btn,fn]:any)=><section className="panel onboard" key={title}><span className="bubble"><Icon/></span><h2>{title}</h2><p>{caption}</p>{me.role!=="viewer"&&<button className="btn" onClick={fn}>{btn}<ArrowLeft size={15}/></button>}</section>)}</div>}
 </div>
}

