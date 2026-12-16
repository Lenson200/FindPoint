"use client";
import Link from "next/link";
import { Building2, PackageSearch, UserRound } from "lucide-react";
import { useLocale } from "@/components/LocaleProvider";

export default function Portals(){
 const {locale}=useLocale(); const en=locale==="en";
 const portals=en?[
  {icon:UserRound,title:"Customer account",text:"Access account pricing, place wholesale enquiries and prepare for online ordering.",label:"Sign in / request access",href:"/account",className:""},
  {icon:PackageSearch,title:"Weekly produce pre-orders",text:"Open the customer form, select products and quantities, and request a quotation before the next shipment closes.",label:"Start customer quotation",href:"https://findpoint-api-64556029925.me-central1.run.app/preorders/",className:""},
  {icon:Building2,title:"Supplier portal",text:"Register products and capabilities with our sourcing and procurement team.",label:"Register as a supplier",href:"/contact?type=supplier",className:""},
  {icon:PackageSearch,title:"Order tracking",text:"Track a submitted quotation or order using your Find Point reference.",label:"Track an order",href:"/tracking",className:""},
 ]:[
  {icon:UserRound,title:"حساب العميل",text:"اطلب أسعار حسابك واستفسارات الجملة واستعد للطلبات الإلكترونية.",label:"تسجيل الدخول / طلب وصول",href:"/account",className:""},
  {icon:PackageSearch,title:"الطلبات المسبقة الأسبوعية",text:"افتح نموذج العميل، واختر المنتجات والكميات، واطلب عرض سعر قبل إغلاق الشحنة التالية.",label:"ابدأ طلب عرض سعر",href:"https://findpoint-api-64556029925.me-central1.run.app/preorders/",className:""},
  {icon:Building2,title:"بوابة الموردين",text:"سجل منتجاتك وقدراتك لدى فريق التوريد والمشتريات.",label:"سجل كمورد",href:"/contact?type=supplier",className:""},
  {icon:PackageSearch,title:"تتبع الطلب",text:"تتبع عرض سعر أو طلباً باستخدام مرجع فايند بوينت.",label:"تتبع طلب",href:"/tracking",className:""},
 ];
 return <main><title>{en?"Business Portals | Find Point Qatar":"بوابات الأعمال | فايند بوينت قطر"}</title><meta name="description" content="Customer, supplier and order tracking portals from Find Point Trading & Services." /><section className="page-hero"><div className="container"><div className="breadcrumb">Find Point / {en?"Portals":"البوابات"}</div><h1>{en?<>Your business,<br/>connected.</>:<>أعمالك،<br/>متصلة.</>}</h1><p className="lead">{en?"A growing digital platform for Find Point customers, suppliers and order teams.":"منصة رقمية متنامية لعملاء فايند بوينت والموردين وفرق الطلبات."}</p></div></section><section className="section"><div className="container portal-grid">{portals.map(({icon:Icon,...portal})=><article className="portal-card" key={portal.title}><Icon size={36} color="var(--gold)" strokeWidth={1.5}/><h3>{portal.title}</h3><p className="muted">{portal.text}</p>{portal.href.startsWith("http") ? <a className="text-link" href={portal.href}>{portal.label} →</a> : <Link className="text-link" href={portal.href}>{portal.label} →</Link>}</article>)}</div></section></main>;
}
