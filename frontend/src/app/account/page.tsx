"use client";
import Link from "next/link";
import { useLocale } from "@/components/LocaleProvider";
import { useState } from "react";
import { reportClientError } from "@/lib/error-reporting";

export default function Account(){
 const {locale}=useLocale();const en=locale==="en";const [status,setStatus]=useState("");
 async function login(event:React.FormEvent<HTMLFormElement>){
  event.preventDefault();const data=Object.fromEntries(new FormData(event.currentTarget));
  try{const response=await fetch(`${process.env.NEXT_PUBLIC_API_URL||"http://localhost:8000/api/v1"}/accounts/login/`,{method:"POST",headers:{"Content-Type":"application/json"},credentials:"include",body:JSON.stringify(data)});const body=await response.json();if(!response.ok)throw new Error(body.detail||"Sign in failed");setStatus(en?`Welcome ${body.full_name || body.email || body.username}. Your account is ready.`:`مرحباً ${body.full_name || body.email || body.username}. حسابك جاهز.`);}catch(error){reportClientError("account-signin");setStatus(error instanceof Error?error.message:"Sign in failed");}
 }
 return <main><title>{en?"Customer Sign In | Find Point":"تسجيل دخول العميل | فايند بوينت"}</title><meta name="robots" content="noindex,follow" /><section className="page-hero"><div className="container"><div className="breadcrumb">{en?"Business portal":"بوابة الأعمال"} / {en?"Customer account":"حساب العميل"}</div><h1>{en?"Customer sign in.":"تسجيل دخول العميل."}</h1><p className="lead">{en?"Approved wholesale customers can access tailored account services.":"يمكن لعملاء الجملة المعتمدين الوصول إلى خدمات الحساب المخصصة."}</p></div></section><section className="section"><div className="container" style={{maxWidth:620}}> <form className="form-card" onSubmit={login}><div className="field"><label htmlFor="email">{en?"Work email":"بريد العمل"}</label><input id="email" name="email" type="email" required/></div><div className="field" style={{marginTop:18}}><label htmlFor="password">{en?"Password":"كلمة المرور"}</label><input id="password" name="password" type="password" required/></div><button className="button" style={{marginTop:25}}>{en?"Sign in":"تسجيل الدخول"}</button>{status&&<div className="form-status">{status}</div>}<p className="muted">{en?"Need an account?":"تحتاج إلى حساب؟"} <Link className="text-link" href="/contact?type=general">{en?"Request customer access":"اطلب وصول العميل"}</Link></p></form></div></section></main>
}
