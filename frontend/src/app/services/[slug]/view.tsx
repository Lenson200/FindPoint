"use client";
import Link from "next/link";
import { ArrowRight, CheckCircle2 } from "lucide-react";
import { useLocale } from "@/components/LocaleProvider";
import { ServiceIcon } from "@/components/Icons";

type Props = {service:{slug:string;icon:string;number:string;en:{title:string;short:string;description:string};ar:{title:string;short:string;description:string}}};
export function ServicePage({service}:Props) {
  const {locale}=useLocale(); const content=service[locale]; const en=locale==="en";
  const points=en?["Requirement and scope review","Transparent proposal and commercial clarity","Supplier or partner coordination","Responsive follow-through and delivery support"]:["مراجعة المتطلبات والنطاق","مقترح واضح وشفافية تجارية","تنسيق الموردين أو الشركاء","متابعة سريعة ودعم التنفيذ"];
  return <main><section className="page-hero"><div className="container"><div className="breadcrumb"><Link href="/">{en?"Home":"الرئيسية"}</Link> / {en?"Services":"الخدمات"} / {service.number}</div><div className="icon" style={{width:70,height:70,background:"var(--navy)",color:"#fff",display:"grid",placeItems:"center",borderRadius:"50%",marginBottom:28}}><ServiceIcon name={service.icon} size={32}/></div><h1>{content.title}</h1><p className="lead">{content.description}</p><div className="hero-actions"><Link className="button" href={`/contact?type=${service.slug==="events-venues"?"event":service.slug==="management-consultancy"?"consultation":"quotation"}`}>{en?"Discuss your requirement":"ناقش احتياجك"} <ArrowRight size={17}/></Link></div></div></section>
    <section className="section"><div className="container feature-grid" style={{alignItems:"start"}}><div><p className="eyebrow">{en?"A connected approach":"نهج مترابط"}</p><h2>{en?"From your requirement to the right outcome.":"من احتياجك إلى النتيجة المناسبة."}</h2><p className="lead">{en?"A focused, practical process gives you one point of contact and a clear way forward.":"عملية مركزة وعملية تمنحك نقطة اتصال واحدة وطريقاً واضحاً للأمام."}</p></div><div>{points.map((point,i)=><div key={point} style={{display:"flex",gap:16,padding:"20px 0",borderBottom:"1px solid var(--line)"}}><CheckCircle2 color="var(--gold)"/><span><strong>0{i+1}</strong> &nbsp; {point}</span></div>)}</div></div></section>
    <section className="cta-band"><div className="container cta-inner"><div><h2>{en?"Ready for a tailored proposal?":"جاهز لمقترح مخصص؟"}</h2><p>{en?"Send your requirements and we will bring in the right Find Point specialist.":"أرسل متطلباتك وسندخل المتخصص المناسب من فايند بوينت."}</p></div><Link href="/contact?type=quotation" className="button button--light">{en?"Request a quotation":"اطلب عرض سعر"}</Link></div></section></main>;
}
