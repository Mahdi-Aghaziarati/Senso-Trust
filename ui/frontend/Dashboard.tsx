"use client"
import React,{useEffect,useState} from 'react'
import {LayoutDashboard,RadioTower,FileChartColumn,Settings2,Bell,LogOut,Plus,UploadCloud,ScanLine,Menu,X,ChevronLeft,ShieldCheck,UserPlus,Trash2,Activity,PanelRight,RefreshCw,Info} from 'lucide-react'
import {offline,useGet,request,toast,go,Mark,Join,Modal,Form,Field,fa,date,Badge} from './core'
import {Manage,Home,Alerts,Devices,Detail} from './Live'
import {NewAnalysis,Analysis,Jobs} from './Offline'

const nav:any[]=[["home","نمای کلی",LayoutDashboard],["devices","دستگاه‌ها",RadioTower],["analyses","تحلیل آفلاین",ScanLine],["alerts","هشدارها",Bell],["reports","گزارش‌ها",FileChartColumn],["settings","تنظیمات",Settings2]]
function Settings({me,rev,refresh,reload}:any){
 const data=useGet("/settings",rev),[member,open]=useState(false)
 return <div className="stack"><div className="grid2"><section className="panel"><div className="row"><h2>حساب کاربری</h2><Badge s={me.role}/></div>
 <p><bdi>{me.email}</bdi></p>{me.role==="owner"&&!offline?<Form submit="ذخیره" on={async d=>{await request("/settings","PATCH",d);await reload();toast("نام سازمان تغییر کرد")}}><Field name="name" label="نام سازمان" defaultValue={me.name} maxLength={90}/></Form>:<p>{me.name}</p>}</section>
 <section className="panel"><div className="row"><h2>پلن فعلی</h2><span className="badge online">{me.plan}</span></div>
 <div className="line">تعداد دستگاه / کاربر<span>{fa(me.max_devices)} دستگاه و {fa(me.max_users)} کاربر</span></div><div className="line">تاریخچهٔ قابل مشاهده<span>{fa(me.history_days)} روز</span></div><div className="line">تحلیل ماهانه<span>{fa(me.max_jobs)} فایل تا {fa(me.max_mb)} مگابایت</span></div></section></div>
 {me.role==="owner"&&!offline&&<><section className="panel"><div className="row"><h2>اعضای سازمان</h2><button className="btn" onClick={()=>open(true)} disabled={data?.users?.length>=me.max_users}><UserPlus size={16}/>افزودن عضو</button></div>
 {data?.users.map(v=><div className="line" key={v.id}><bdi>{v.email}</bdi><div className="actions"><Badge s={v.role}/>{v.role!=="owner"&&<button className="icon danger" title="حذف عضو" onClick={async()=>{if(confirm("دسترسی این عضو حذف شود؟"))try{await request("/users/"+v.id,"DELETE");refresh()}catch(e){toast(e.message,true)}}}><Trash2 size={16}/></button>}</div></div>)}</section>
 <details className="panel"><summary>فعالیت‌های اخیر حساب</summary>{data?.audit.map((v,i)=><div className="line" key={i}><bdi>{v.action}</bdi><small><bdi>{v.actor}</bdi> · {date(v.created_at)}</small></div>)}</details></>}
 {member&&<Modal title="افزودن عضو" close={()=>open(false)}><Form submit="ایجاد دسترسی" on={async d=>{await request("/users","POST",d);refresh();open(false)}}><Field name="email" label="ایمیل" dir="ltr" type="email"/><Field name="password" label="رمز عبور عضو" type="password" minLength={12}/><label>نقش<select name="role"><option value="viewer">مشاهده‌گر</option><option value="admin">مدیر</option></select></label></Form></Modal>}
 </div>
}

function Shell({me,reload,logout}:any){
 const [route,routeTo]=useState(location.hash.slice(1)||'home'),[rev,set]=useState(0),[dialog,manage]=useState(null),[mobile,menu]=useState(false)
 const refresh=()=>set(x=>x+1)
 useEffect(()=>{const hash=()=>{menu(false);routeTo(location.hash.slice(1)||"home");refresh()};window.addEventListener('hashchange',hash);return()=>window.removeEventListener('hashchange',hash)},[])
 const [page,id]=route.split("/")
 const s=useGet("/dashboard/summary",rev,10000)
 const title=page==="new"?"تحلیل جدید":page==="devices"&&id?"جزئیات دستگاه":page==="analyses"&&id?"جزئیات تحلیل":nav.find(x=>x[0]===page)?.[1]||"نمای کلی"
 const props={me,rev,refresh,manage,summary:s,devices:s?.devices||[],id,reload}
 const today=new Date().toLocaleDateString("fa-IR",{weekday:"long",day:"numeric",month:"long",year:"numeric"})
 return <div className="shell">
 {mobile&&<button className="veil" aria-label="بستن" onClick={()=>menu(false)}/>}
 <aside className={mobile?"open":""}>
 <div className="row"><Mark/><button className="icon mobile" onClick={()=>menu(false)}><X/></button></div>
 <div className="org"><div className="avatar">{me.name.slice(0,1)}</div><div className="grow"><strong>{me.name}</strong><small>{me.plan}{me.demo?" · آزمایشی":""}</small></div></div>
 <small className="navTitle">فضای کاری</small>
 <nav>{nav.map(([k,t,Icon],i)=><React.Fragment key={k}>{i===5&&<div className="divider"/>}<a href={'#'+k} onClick={()=>menu(false)} className={(page===k||page==="new"&&k==="analyses")?"active":""}><Icon size={20}/>{t}{k==="alerts"&&!!s?.active_alerts&&<span className="count">{fa(s.active_alerts)}</span>}</a></React.Fragment>)}</nav>
 <div className="bottom">
 <div className="account"><div className="avatar">{me.email.slice(0,1).toUpperCase()}</div><div className="grow"><strong>{me.demo?"حساب آزمایشی":me.email.split("@")[0]}</strong><small>{me.role==="owner"?"مالک سازمان":me.role==="admin"?"مدیر":"مشاهده‌گر"}</small></div>{!offline&&<button className="icon" title="خروج از حساب" onClick={logout}><LogOut size={18}/></button>}</div></div>
 </aside>
 <main className="content"><header><div className="actions"><button className="icon mobile" aria-label="منو" onClick={()=>menu(true)}><Menu/></button>
 <a className="crumb" href="#home">{me.name}</a><ChevronLeft className="crumb" size={15}/><b>{title}</b></div>
 <div className="actions"><span className={"sync "+(me.demo?"sim":"")}><i/>{me.demo?"دادهٔ شبیه‌سازی‌شده":s?"پایش آنلاین":"در حال اتصال"}</span>
 <button className="icon" title="به‌روزرسانی" onClick={()=>{refresh();toast("در حال به‌روزرسانی")}}><RefreshCw size={17}/></button><button className="icon bell" title="هشدارها" onClick={()=>go("alerts")}><Bell size={20}/>{!!s?.active_alerts&&<i/>}</button></div></header>
 <div className="canvas">{offline&&<div className="offlinebar">نسخهٔ مستقل · دستگاه‌ها شبیه‌سازی شده‌اند. فایل‌ها در همین مرورگر تحلیل می‌شوند و با بازخوانی صفحه پاک می‌شوند.</div>}
 <div className="row heading"><div><h1>{page==="home"?"داشبورد پایش":title}</h1><small>{page==="home"?today:page==="devices"?"دستگاه پس از ۵ دقیقه بدون پیام، آفلاین می‌شود.":page==="analyses"?"داده‌های ثبت‌شدهٔ یک حسگر را بررسی کنید.":me.name}</small></div>
 {me.role!=="viewer"&&!id&&<div className="actions">{!offline&&["home","devices"].includes(page)&&<button className="btn" onClick={()=>manage({mode:"add"})}><Plus size={18}/>افزودن دستگاه</button>}{["home","analyses","reports"].includes(page)&&<button className="primary" onClick={()=>go("new")}><UploadCloud size={18}/>تحلیل جدید</button>}</div>}</div>
 {!s?<div className="empty"><div className="spinner"/></div>:
 page==="settings"?<Settings {...props}/>:page==="alerts"?<Alerts {...props}/>:page==="devices"?id?<Detail {...props}/>:<Devices {...props}/>:page==="analyses"?id?<Analysis key={id} {...props}/>:<Jobs {...props}/>:page==="new"?<NewAnalysis me={me}/>:page==="reports"?<Jobs {...props} reports/>:<Home {...props}/>}
 {dialog&&<Manage task={dialog} close={()=>manage(null)} refresh={refresh}/>}
 <footer><Info size={14}/> موارد مشکوک به بررسی انسانی نیاز دارند.</footer>
 </div></main></div>
}
export default function Dashboard(){
 const [me,set]=useState<any>(undefined),[msg,show]=useState<any>()
 async function reload(){try{set(await request('/auth/me'))}catch{set(null)}}
 useEffect(()=>{
    let t:any
    const f=(e:any)=>{show(e.detail);clearTimeout(t);t=setTimeout(()=>show(null),3500)}
    const lost=()=>set(null)
    window.addEventListener('toast',f);window.addEventListener('sessionlost',lost);reload()
    return()=>{window.removeEventListener('toast',f);window.removeEventListener('sessionlost',lost);clearTimeout(t)}
 },[])
 return <>{me===undefined?<div className="splash"><Mark/></div>:me?<Shell me={me} reload={reload} logout={async()=>{try{await request('/auth/logout','POST');go("home");set(null)}catch(e){toast(e.message,true)}}}/>:<Join done={()=>{go("home");reload()}}/>}{msg&&<div role="status" className={"toast "+(msg.bad?"bad":"")}>{msg.msg}</div>}</>
}

