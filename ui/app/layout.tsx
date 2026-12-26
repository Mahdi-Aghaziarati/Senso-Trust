import React from 'react'
import './base.css'
export const metadata={title:'SensoTrust Cloud | پایش حسگرها',icons:{icon:'/mark.svg'}}
export default function Layout({children}:{children:React.ReactNode}){
 return <html lang="fa" dir="rtl"><body className="min-h-screen antialiased selection:bg-violet-800">{children}</body></html>
}
