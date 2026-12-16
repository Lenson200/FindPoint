"use client";
import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useLocale } from "@/components/LocaleProvider";
import { products } from "@/lib/content";
import { reportClientError } from "@/lib/error-reporting";

type CatalogueProduct = {
  id: number | string;
  name: string;
  name_ar?: string;
  ar?: string;
  category: string;
  unit?: string;
  pack?: string;
  image_url?: string;
  image?: string;
  imageCredit?: string;
  imageCreditUrl?: string;
  price?: string;
};

export function Catalogue(){
  const {locale}=useLocale(); const en=locale==="en"; const [category,setCategory]=useState("all");
  const [items,setItems]=useState<CatalogueProduct[]>(products);
  const [catalogueError,setCatalogueError]=useState("");
  useEffect(()=>{
    fetch(`${process.env.NEXT_PUBLIC_API_URL||"http://localhost:8000/api/v1"}/products/`)
      .then(async response=>{if(!response.ok)throw new Error("Catalogue service unavailable");return response.json();})
      .then(data=>{
        if(Array.isArray(data.results)){
          const staticNames=new Set(products.map(product=>product.name.toLowerCase()));
          setItems([...products,...data.results.filter((item:CatalogueProduct)=>!staticNames.has(item.name.toLowerCase()))]);
        }
      })
      .catch(()=>{reportClientError("catalogue-load");setCatalogueError(en?"The live catalogue is temporarily unavailable; featured supply categories are shown.":"الدليل المباشر غير متاح مؤقتاً؛ تُعرض فئات التوريد المميزة.");});
  },[en]);
  const categoryValues=[...new Set(items.map(item=>item.category))];
  const categories=["all",...categoryValues];
  const labels=[en?"All categories":"جميع الفئات",...categoryValues];
  const visible=items.filter((item)=>category==="all"||item.category===category);
  return <main><section className="page-hero"><div className="container"><div className="breadcrumb">Find Point / {en?"Wholesale":"الجملة"}</div><h1>{en?<>Wholesale,<br/>with business in mind.</>:<>الجملة،<br/>مُصممة للأعمال.</>}</h1><p className="lead">{en?"Explore our initial B2B catalogue and tell us what you need. Final availability, specifications and account pricing are confirmed in your tailored proposal.":"استكشف دليل الأعمال الأولي وأخبرنا بما تحتاجه. يتم تأكيد التوفر والمواصفات وأسعار الحساب في مقترحك المخصص."}</p></div></section>
    <section className="section"><div className="container">{catalogueError&&<div className="form-status" role="status">{catalogueError}</div>}<div className="filter-row">{categories.map((value,index)=><button key={value} className={`filter-button ${category===value?"active":""}`} onClick={()=>setCategory(value)}>{labels[index]}</button>)}</div><div className="product-grid">{visible.map((product)=><article className="product-card" key={product.id}>{(product.image_url||product.image)&&<Image src={product.image_url||product.image||""} alt={locale==="en"?product.name:product.name_ar||product.ar||product.name} width={600} height={450} sizes="(max-width: 520px) 100vw, (max-width: 1050px) 50vw, 25vw"/>}<div className="product-card-body"><p className="eyebrow">{product.category}</p><h3>{locale==="en"?product.name:product.name_ar||product.ar||product.name}</h3><p className="muted">{product.pack||product.unit}</p>{product.imageCredit&&<p className="muted" style={{fontSize:12}}>{en?"Photo: ":"الصورة: "}<a href={product.imageCreditUrl} target="_blank" rel="noreferrer">{product.imageCredit}</a></p>}<Link className="text-link" href={`/contact?type=quotation&product=${product.id}`}>{en?"Request bulk price":"اطلب سعر الجملة"} →</Link></div></article>)}</div>
      <div className="form-card" style={{marginTop:60,display:"flex",justifyContent:"space-between",gap:30,alignItems:"center",flexWrap:"wrap"}}><div><h3>{en?"Need customer-specific pricing?":"تحتاج أسعاراً مخصصة؟"}</h3><p className="muted">{en?"Create a wholesale account or request a commercial proposal for recurring supply.":"أنشئ حساب جملة أو اطلب مقترحاً تجارياً للتوريد المتكرر."}</p></div><Link href="/portals" className="button">{en?"Explore business portals":"استكشف بوابات الأعمال"}</Link></div>
    </div></section></main>;
}
