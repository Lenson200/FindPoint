"use client";
import { Mail, MapPin, MessageCircle, Phone } from "lucide-react";
import { EnquiryForm } from "@/components/EnquiryForm";
import { useLocale } from "@/components/LocaleProvider";
import { Suspense } from "react";

function ContactContent() {
  const { locale } = useLocale(); const en = locale === "en";
  const number = process.env.NEXT_PUBLIC_WHATSAPP_NUMBER || "97450419367";
  return <main>
    <title>{en?"Contact & Enquiries | Find Point Qatar":"تواصل واستفسارات | فايند بوينت قطر"}</title>
    <meta name="description" content="Contact Find Point Trading & Services in Doha for wholesale, trading, event, sourcing and consultancy enquiries." />
    <section className="page-hero"><div className="container"><div className="breadcrumb">Find Point / {en?"Contact":"تواصل"}</div><h1>{en?<>Let's find your<br/>point of possibility.</>:<>لنكتشف نقطة<br/>إمكاناتك.</>}</h1><p className="lead">{en?"Share what you need. We will connect your enquiry to the right commercial, wholesale, events or advisory team.":"شاركنا احتياجك. سنربط استفسارك بالفريق التجاري أو فريق الجملة أو الفعاليات أو الاستشارات المناسب."}</p></div></section>
    <section className="section"><div className="container contact-layout">
      <aside className="contact-details"><p className="eyebrow">{en?"Talk to us":"تحدث معنا"}</p><h2>{en?"One enquiry. The right connection.":"استفسار واحد. الاتصال المناسب."}</h2><p>{en?"Our business hours are Sunday to Thursday, 8:00–17:00 Qatar time.":"ساعات العمل من الأحد إلى الخميس، 8:00–17:00 بتوقيت قطر."}</p><a href="mailto:info@findpointco.com"><Mail size={18}/> info@findpointco.com</a><a href="mailto:sales@findpointco.com"><Mail size={18}/> sales@findpointco.com</a><a href="tel:+97450419367"><Phone size={18}/> +974 5041 9367</a><a href={`https://wa.me/${number}`}><MessageCircle size={18}/> {en?"Message us on WhatsApp":"راسلنا عبر واتساب"}</a><p><MapPin size={18}/> Doha, Qatar</p></aside>
      <div><Suspense fallback={<div className="form-card">{en?"Loading enquiry form...":"جارٍ تحميل النموذج..."}</div>}><EnquiryForm /></Suspense><p className="muted" style={{fontSize:".78rem"}}>{en?"For an urgent matter, contact us directly by phone or WhatsApp.":"للحالات العاجلة، يرجى التواصل معنا مباشرة عبر الهاتف أو واتساب."}</p></div>
    </div><div className="container"><div className="map"><iframe title="Find Point location in Doha, Qatar" src="https://www.google.com/maps?q=25.26356%2C51.54182&output=embed" width="100%" height="100%" style={{border:0}} loading="lazy" referrerPolicy="no-referrer-when-downgrade" /></div></div></section>
  </main>;
}
export default ContactContent;
