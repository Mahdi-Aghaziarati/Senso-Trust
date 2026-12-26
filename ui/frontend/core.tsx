import React,{useState,useEffect} from "react"
import {ChevronLeft,X,ShieldCheck,Download,AlertTriangle,Check,ArrowLeft,Activity,Clipboard,FileDown} from "lucide-react"
import Chart from "./Chart"

export type Row=Record<string,any>
export const offline=typeof window==="undefined"?null:(window as any).portable
export const api="/api/v1"
export const fa=(v:any)=>Number(v||0).toLocaleString("fa-IR",{maximumFractionDigits:2})
export const date=(s:string)=>s?new Date(s).toLocaleString("fa-IR",{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"}):"—"
export const names={normal:"عادی",review:"نیازمند بررسی",anomaly:"ناهنجاری",high:"ریسک بالا",queued:"در صف",uploaded:"آماده",failed:"خطا",processing:"در حال تحلیل",completed:"تکمیل شده",offline:"آفلاین",online:"آنلاین",disabled:"غیرفعال",owner:"مالک",admin:"مدیر",viewer:"مشاهده‌گر"}
export const reason=(r:string[])=>r?.map(k=>({classifier:"کلاس انحراف با اطمینان بالا",reconstruction:"خطای بازسازی بالاتر از آستانه",gap:"وقفه در شمارنده",clock:"زمان نامرتب",skew:"اختلاف ساعت حسگر و سرور",range:"خارج از محدودهٔ فیزیکی"})[k]).join("، ")||"در محدودهٔ مدل"
export const colors={normal:"#39d2b2",review:"#f1b969",anomaly:"#9985ff",high:"#fc7888"}
export function Badge({s}:{s:string}){return <span className={"badge "+s}>{names[s]||s}</span>}
export function toast(msg:string,bad=false){window.dispatchEvent(new CustomEvent('toast',{detail:{msg,bad}}))}
export async function request(path:string,method="GET",data?:any){
 if(offline)return offline.local(path,method,data)
 let form=data instanceof FormData
 let res=await fetch(api+path,{method,headers:!form&&data?{'Content-Type':'application/json'}:{},body:form?data:data?JSON.stringify(data):undefined})
 let json=await res.json().catch(()=>null)
 if(!res.ok){
    if(res.status===401&&!path.startsWith('/auth/'))window.dispatchEvent(new Event("sessionlost"))
    throw Error(typeof json?.detail==='string'?json.detail:'درخواست انجام نشد. اتصال به سرویس را بررسی کنید')
 }
 return json
}
export function useGet<T=any>(path:string,rev=0,interval=0){
 const [value,set]=useState<{path:string,data:T}>()
 useEffect(()=>{
   if(!path)return
   let alive=true,t:any
   async function get(){
     try{let d=await request(path);if(alive)set({path,data:d})}
     catch(e){if(alive)toast(e.message,true)}
     if(alive&&interval)t=setTimeout(get,interval)
   }
   get();return ()=>{alive=false;clearTimeout(t)}
 },[path,rev,interval])
 return value?.path===path?value.data:undefined
}
export const go=(s:string)=>{window.location.hash=s;window.scrollTo(0,0)}
export function Mark(){return <div className="brand" dir="ltr"><span><svg width="31" height="31" viewBox="0 0 32 32" fill="none" stroke="white" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 7L16 2 28 7V15Q28 24 16 30Q4 24 4 15Z"/><path d="M7 16H12L15 10 18 21 21 15H25"/></svg></span><div>Senso<span>Trust</span><small>C L O U D</small></div></div>}
export function Modal({title,close,children}:any){
 useEffect(()=>{const fn=e=>{if(e.key==='Escape')close()};window.addEventListener('keydown',fn);return()=>window.removeEventListener('keydown',fn)},[])
 return <div className="shade" onMouseDown={e=>{if(e.target===e.currentTarget)close()}}><div role="dialog" aria-modal="true" aria-label={title} className="panel modal"><div className="row"><h2>{title}</h2><button className="icon" aria-label="بستن" onClick={close}><X/></button></div>{children}</div></div>
}
export function Field({name,label,type="text",...etc}:any){return <label>{label}<input type={type} name={name} required {...etc}/></label>}
export function Form({on,children,submit,extra}:any){
 const [busy,set]=useState(false),[error,err]=useState('')
 return <form className="form" onSubmit={async e=>{e.preventDefault();if(busy)return;err('');set(true)
 try{await on(Object.fromEntries(new FormData(e.currentTarget)))}catch(ex){err(ex.message)}finally{set(false)}}}>
 {children}{error&&<div className="error">{error}</div>}
 <button className="primary" disabled={busy}>{busy?"در حال انجام…":submit}<ArrowLeft size={17}/></button>{extra}</form>
}
export function Join({done}:any){
 const [newUser,set]=useState(false),[busy,setBusy]=useState(false)
 const health=useGet("/health")
 return <main className="join">
 <section className="access">
 <Mark/><div className="accessbody"><h1>{newUser?"ساخت حساب کاربری":"ورود به داشبورد"}</h1><p>{newUser?"یک فضای مستقل برای حسگرها و تحلیل‌های خود بسازید.":"برای مشاهدهٔ وضعیت حسگرها وارد حساب خود شوید."}</p>
 <Form key={String(newUser)} submit={newUser?"ایجاد حساب":"ورود به حساب"} on={async data=>{await request(newUser?"/auth/register":"/auth/login","POST",data);done()}}>
 {newUser&&<Field name="name" label="نام سازمان یا آزمایشگاه" maxLength={90}/>}
 {newUser&&<Field name="invite" label="کد دعوت سازمان" type="password" autoComplete="off" dir="ltr" maxLength={128}/>}
 <Field name="email" label="ایمیل" placeholder="you@example.com" type="email" autoComplete="username" dir="ltr"/>
 <Field name="password" label="رمز عبور" type="password" dir="ltr" placeholder={newUser?"حداقل ۱۲ کاراکتر":"••••••••"} minLength={12} autoComplete={newUser?"new-password":"current-password"}/>
 </Form>
 <div className="switch">{newUser?"قبلاً ثبت‌نام کرده‌اید؟":"حساب کاربری ندارید؟"} <button className="link" onClick={()=>set(!newUser)}>{newUser?"ورود":"ثبت‌نام"}</button></div>
 {health?.demo&&<><div className="separator">یا</div><button className="demoBtn" disabled={busy} onClick={async()=>{setBusy(true);try{await request("/auth/demo","POST");done()}catch(e){toast(e.message,true)}finally{setBusy(false)}}}><Activity/>{busy?"آماده‌سازی حسگرها…":"مشاهدهٔ داشبورد آزمایشی"}</button><small className="center">با دادهٔ شبیه‌سازی‌شده و بدون نیاز به دستگاه</small></>}
 </div>
 <small className="legal" dir="ltr">SensoTrust Cloud  &nbsp; / &nbsp; SimurghSec</small>
 </section>
 <section className="scene">
 <div className="mesh"/><div className="livepill"><span className="light"/> IOT  &nbsp;·&nbsp;  SENSOR INTEGRITY</div>
 <svg viewBox="0 0 660 490" className="hero" fill="none" aria-hidden="true">
 <defs><linearGradient id="s" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#82f1ea"/><stop offset=".41" stopColor="#aa9dff"/><stop offset="1" stopColor="#6949f3"/></linearGradient><linearGradient id="glass" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#384480"/><stop offset=".66" stopColor="#25205d"/><stop offset="1" stopColor="#392796"/></linearGradient><filter id="glow"><feGaussianBlur stdDeviation="8"/></filter><path id="shield" d="M330 83 L450 128 V216 Q450 305 330 373 Q210 305 210 216 V128Z"/></defs>
 {Array.from({length:9},(_,i)=><ellipse key={i} cx="330" cy={370+i*5} rx={98+i*24} ry={22+5*i} stroke="#8879ff" opacity={.67-i*.07} strokeDasharray={i%2?'3 7':''}/>)}
 {[0,1,2].map(i=><g key={i}><circle cx="330" cy="220" r={172+i*24} stroke="#b5abfc" opacity=".22" strokeDasharray={i===1?"3 9":"1 4"}/></g>)}
 {[-1,1].map(k=><g key={k} transform={'translate(330,0) scale('+k+',1)'}>{[0,1,2,3,4].map(i=><g key={i}><path d={'M107 '+(147+i*30)+' H'+(156+i*12)+' l40 '+(i-2)*30+' h80'} stroke="url(#s)" opacity=".6"/><circle cx={196+i*12} cy={87+60*i} r={3} fill={i%2?"#79ebdd":"#a88eff"}/></g>)}</g>)}
 <use href="#shield" stroke="#6458ff" strokeWidth="19" filter="url(#glow)"/><use href="#shield" transform="translate(0 10)" fill="#372898" stroke="#544cd0" strokeWidth="3"/><use href="#shield" fill="url(#glass)" stroke="url(#s)" strokeWidth="5"/>
 <use href="#shield" transform="translate(36.3 25) scale(.89)" stroke="url(#s)" opacity=".75" strokeWidth="1.5"/>
 <path d="M330 96V358Q438 292 438 217V136Z" fill="#776bfa" opacity=".13"/>
 <path id="pulse" d="M252 227 H290 L312 172 341 270 363 209 378 227H409" stroke="url(#s)" strokeWidth="9" strokeLinejoin="round" strokeLinecap="round"/><use href="#pulse" filter="url(#glow)"/>
 </svg><div className="sceneText"><h1>پایش و تحلیل داده‌های حسگر</h1><p>از جریان زندهٔ دستگاه تا بررسی فایل‌های ثبت‌شده</p></div>
 </section></main>
}
export function Export({path}:any){if(offline)return <div className="actions"><button className="btn" onClick={()=>offline.downloadCSV(path)}><Download size={16}/>CSV</button><button className="btn" onClick={()=>window.print()}>چاپ / PDF</button></div>; return <div className="actions">{["pdf","csv"].map(f=><a className="btn" key={f} href={api+path+"/report?format="+f} download><Download size={16}/>{f.toUpperCase()}</a>)}</div>}
export function PanelChart({data,error=false,tools=null,title=""}:any){
 return <section className="panel chartcard"><div className="row"><h2>{title||(error?"خطای بازسازی":"دما و رطوبت")}</h2>{tools}</div>
 <div className="keys"><span><i/>{error?"خطای بازسازی":"دما (°C)"}</span><span><i style={{background:error?"#ff9968":"#38d9bd"}}/>{error?"آستانه":"رطوبت (%)"}</span><span><i style={{background:"#ff887c"}}/>مشکوک</span></div>
 <Chart data={data||[]} error={error}/></section>
}
export function Samples({data}:any){
 if(!data?.length)return <div className="empty">نمونه‌ای برای نمایش نیست</div>
 return <div className="scroll"><table><thead><tr>{["ردیف","زمان حسگر","دما","رطوبت","کلاس و اطمینان","خطا / آستانه","نتیجه","علت"].map(t=><th key={t}>{t}</th>)}</tr></thead><tbody>{data.map((r,i)=><tr key={i}><td>{fa(r.row_number??r.sequence)}</td><td title={r.timestamp}>{date(r.timestamp)}</td><td dir="ltr">{fa(r.temperature)}°</td><td>{fa(r.humidity)}٪</td><td>{r.xgboost_class?(r.xgboost_class==="normal"?"عادی":"انحراف")+" · "+fa(r.xgboost_probabilities[r.xgboost_class]*100)+"٪":"—"}</td><td dir="ltr">{r.threshold!=null?r.reconstruction_error.toFixed(4)+' / '+r.threshold.toFixed(4):"—"}</td><td><Badge s={r.final_status}/></td><td className="wrap">{reason(r.reasons)}</td></tr>)}</tbody></table></div>
}
export function Copy({value}:any){return <div className="copy" dir="ltr"><code>{value}</code><button type="button" className="icon" aria-label="کپی" onClick={async()=>{try{await navigator.clipboard.writeText(value);toast("کپی شد")}catch{toast("متن را انتخاب و کپی کنید",true)}}}><Clipboard size={16}/></button></div>}

