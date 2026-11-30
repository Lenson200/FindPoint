"use client";

import Link from "next/link";
import Image from "next/image";
import { ArrowRight, Check, MessageCircle } from "lucide-react";
import { services, copy } from "@/lib/content";
import { useLocale } from "@/components/LocaleProvider";
import { ServiceIcon } from "@/components/Icons";
import { WhatsApp } from "@/components/WhatsApp";

export default function Home() {
  const { locale } = useLocale();
  const t = copy[locale];
  const whatsappNumber = process.env.NEXT_PUBLIC_WHATSAPP_NUMBER || "97400000000";
  return <main>
    <section className="hero">
      <div className="container hero-inner">
        <div className="hero-content">
          <p className="eyebrow">{t.heroEyebrow}</p>
          <h1>{t.heroTitle}<em>{t.heroAccent}</em></h1>
          <p>{t.heroText}</p>
          <div className="hero-actions">
            <Link className="button button--light" href="#services">{t.explore} <ArrowRight size={17} /></Link>
            <Link className="button button--ghost" style={{color:"#fff",borderColor:"rgba(255,255,255,.45)"}} href="/contact">{t.talk}</Link>
          </div>
        </div>
      </div>
    </section>
    <div className="container stats">{t.statValues.map((value, index) => <div className="stat" key={value}><strong>{value}</strong><span>{t.stats[index]}</span></div>)}</div>
    <section className="section" id="services">
      <div className="container">
        <div className="section-heading">
          <div><p className="eyebrow">{t.builtFor}</p><h2>{t.serviceTitle}</h2></div>
          <p className="muted" style={{maxWidth:410}}>{t.serviceBody}</p>
        </div>
        <div className="service-grid">
          {services.map((service) => <Link href={`/services/${service.slug}`} className="service-card" key={service.slug}>
            <span className="service-number">{service.number} / 05</span><div className="icon"><ServiceIcon name={service.icon} /></div>
            <h3>{service[locale].title}</h3><p>{service[locale].short}</p>
            <span className="service-link">{t.discover} &nbsp; →</span>
          </Link>)}
        </div>
      </div>
    </section>
    <section className="split">
      <div className="split-image" role="img" aria-label="Fresh produce and premium wholesale goods" style={{backgroundImage:"url('https://images.unsplash.com/photo-1542838132-92c53300491e?auto=format&fit=crop&w=1200&q=85')"}} />
      <div className="split-copy">
        <div><p className="eyebrow">{t.wholesale}</p><h2>{t.wholesaleTitle}</h2><p>{t.wholesaleBody}</p>
          <ul style={{listStyle:"none",padding:0,margin:"27px 0"}}>
            {["Coffee & Tea", "Fresh produce", "Premium dates"].map((item,index)=><li key={item} style={{display:"flex",gap:12,marginBottom:9}}><Check size={18} color="#e4b54e" />{locale==="en"?item:["القهوة والشاي","منتجات طازجة","تمور فاخرة"][index]}</li>)}
          </ul>
          <Link href="/wholesale" className="button button--light">{t.browse} <ArrowRight size={17} /></Link>
        </div>
      </div>
    </section>
    <section className="section">
      <div className="container">
        <div className="section-heading"><div><p className="eyebrow">{t.why}</p><h2>{t.whyTitle}</h2></div><p className="lead" style={{maxWidth:420}}>{t.intro}</p></div>
        <div className="feature-grid">{t.features.map((feature,index)=><div className="feature" key={feature[0]}><span className="feature-icon">0{index+1}</span><div><h3>{feature[0]}</h3><p>{feature[1]}</p></div></div>)}</div>
      </div>
    </section>
    <section className="section section--tint">
      <div className="container">
        <div className="knowcents">
          <div><p className="eyebrow">{t.knowcents}</p><h2>{t.knowcentsTitle}</h2><p className="lead">{t.knowcentsBody}</p><Link className="button" href="/contact?type=knowcents">{t.join}</Link></div>
          <div className="app-art" aria-hidden="true"><div className="phone"><div className="app-balance">{locale==="en"?"TOTAL BALANCE":"إجمالي الرصيد"}<strong>QAR 24,850</strong></div><div className="bars">{[40,65,50,90,70,115,85].map((height,i)=><i key={i} style={{height}} />)}</div><span style={{fontSize:10,color:"#6c8494"}}>Income & expense overview</span></div></div>
        </div>
      </div>
    </section>
    <section className="cta-band"><div className="container cta-inner"><div><h2>{t.cta}</h2><p>{t.ctaBody}</p></div><div className="cta-actions"><Link className="button button--light" href="/contact">{t.start}</Link><a className="button button--ghost" style={{color:"#fff",borderColor:"rgba(255,255,255,.45)"}} href={`https://wa.me/${whatsappNumber}`} target="_blank" rel="noreferrer"><MessageCircle size={17}/>{t.whatsapp}</a></div></div></section>
    <WhatsApp />
  </main>;
}
