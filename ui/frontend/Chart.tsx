import React from 'react'
import {Area,ComposedChart,CartesianGrid,XAxis,YAxis,Tooltip,ResponsiveContainer,Line} from "recharts"
export default function Chart({data,error=false}:any){
 if(!data?.length)return <div className="empty">هنوز داده‌ای در این بازه ثبت نشده است</div>
 return <div className="mt-4 h-60 w-full min-w-0" dir="ltr"><ResponsiveContainer width="100%" height="100%"><ComposedChart data={data} margin={{top:12,bottom:2,left:-14,right:10}}>
 <CartesianGrid vertical={false} strokeDasharray="3 5" stroke="#31394d"/>
 <XAxis dataKey="timestamp" tickFormatter={v=>new Date(v).toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'})} tick={{fill:'#93a1bf',fontSize:11}} minTickGap={36}/>
 <YAxis width={65} tick={{fill:'#93a1bf',fontSize:11}} domain={['auto','auto']}/>
 <Tooltip labelFormatter={s=>new Date(String(s)).toLocaleString('fa-IR')} contentStyle={{background:'#111827',border:'1px solid #334155',borderRadius:'12px'}}/>
 <Area type="linear" dataKey={error?'reconstruction_error':'temperature'} name={error?'خطای بازسازی':'دما'} strokeWidth={2} stroke="#9881ff" fill="#9881ff" fillOpacity={.12} isAnimationActive={false}
 dot={(p:any)=><circle key={p.index} cx={p.cx} cy={p.cy} r={p.payload.final_status!=="normal"?3:0} fill="#ff887c"/>}/>
 <Line dataKey={error?'threshold':'humidity'} name={error?'آستانه':'رطوبت'} strokeWidth={2} stroke={error?'#ff9968':'#38d9bd'} strokeDasharray={error?'5 5':undefined} dot={false} isAnimationActive={false}/>
 </ComposedChart></ResponsiveContainer></div>
}
