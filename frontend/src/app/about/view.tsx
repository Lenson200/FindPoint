"use client";
import Link from "next/link";
import { useLocale } from "@/components/LocaleProvider";

export function AboutPage() {
  const { locale } = useLocale();
  const en = locale === "en";
  return <main>
    <section className="page-hero"><div className="container"><div className="breadcrumb">Find Point / {en?"About":"من نحن"}</div><h1>{en?<>Business made<br/>more connected.</>:<>الأعمال أكثر<br/>ترابطاً.</>}</h1><p className="lead">{en?"Find Point is a diversified Qatari business partner bringing together trading, wholesale distribution, sourcing, events and advisory capabilities.":"فايند بوينت شريك أعمال قطري متنوع يجمع بين التجارة وتوزيع الجملة والتوريد والفعاليات والخدمات الاستشارية."}</p></div></section>
    <section className="section"><div className="container split" style={{minHeight:440}}>
      <div className="split-image" style={{backgroundImage:"url('https://images.unsplash.com/photo-1522071820081-009f0129c71c?auto=format&fit=crop&w=1200&q=85')",minHeight:440}} />
      <div className="split-copy"><div><p className="eyebrow">{en?"Our purpose":"هدفنا"}</p><h2>{en?"Helping businesses find their next point of growth.":"نساعد الشركات على العثور على نقطة النمو التالية."}</h2><p>{en?"We believe good business starts with a reliable connection. Our role is to understand the objective, bring the right capability together and stay accountable through execution.":"نؤمن بأن الأعمال الجيدة تبدأ باتصال موثوق. دورنا هو فهم الهدف وجمع القدرات المناسبة والبقاء مسؤولين خلال التنفيذ."}</p></div></div>
    </div></section>
    <section className="section section--tint"><div className="container"><div className="section-heading"><div><p className="eyebrow">{en?"How we work":"طريقة عملنا"}</p><h2>{en?"Practical, responsive, relationship-led.":"عملي ومستجيب ويرتكز على العلاقات."}</h2></div></div><div className="feature-grid">
      {(en?[["Understand","We listen closely to your objective, specification and commercial context."],["Connect","We identify the right supplier, venue, product or specialist for the need."],["Coordinate","We bring the moving parts together with clear ownership and communication."],["Deliver","We focus on timely follow-through and a relationship that continues."]]:[["نفهم","نستمع بعناية إلى هدفك ومواصفاتك وسياقك التجاري."],["نربط","نحدد المورد أو القاعة أو المنتج أو المتخصص المناسب للحاجة."],["ننسق","نجمع العناصر المختلفة بملكية وتواصل واضحين."],["ننفذ","نركز على المتابعة في الوقت المناسب وعلاقة مستمرة."]]).map(([title,text],i)=><div className="feature" key={title}><span className="feature-icon">0{i+1}</span><div><h3>{title}</h3><p>{text}</p></div></div>)}
    </div></div></section>
    <section className="section"><div className="container cta-inner" style={{color:"var(--ink)"}}><div><p className="eyebrow">{en?"Open for business":"نرحب بالأعمال"}</p><h2>{en?"Start a conversation with Find Point.":"ابدأ حواراً مع فايند بوينت."}</h2></div><Link href="/contact" className="button">{en?"Contact our team":"تواصل مع فريقنا"}</Link></div></section>
  </main>;
}
