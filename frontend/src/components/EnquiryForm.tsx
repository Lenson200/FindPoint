"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useLocale } from "./LocaleProvider";
import { reportClientError } from "@/lib/error-reporting";

const enquiryTypes = ["general", "quotation", "supplier", "event", "consultation", "knowcents"] as const;
type FormState = "idle" | "submitting" | "success" | "error";

export function EnquiryForm({ defaultType = "general" }: { defaultType?: string }) {
  const search = useSearchParams();
  const { locale } = useLocale();
  const [state, setState] = useState<FormState>("idle");
  const [message, setMessage] = useState("");
  const [type, setType] = useState(enquiryTypes.includes(defaultType as typeof enquiryTypes[number]) ? defaultType : "general");
  useEffect(() => {
    const requested = search.get("type");
    if (requested && enquiryTypes.includes(requested as typeof enquiryTypes[number])) setType(requested);
  }, [search]);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setState("submitting");
    setMessage("");
    const data = Object.fromEntries(new FormData(form));
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1"}/enquiries/`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || Object.values(body).flat().join(" "));
      setState("success");
      setMessage(locale === "en" ? "Thank you. Your enquiry has been routed to the right Find Point team." : "شكراً لك. تم توجيه استفسارك إلى فريق فايند بوينت المناسب.");
      form.reset();
      setType("general");
    } catch (error) {
      reportClientError("enquiry-submit");
      setState("error");
      setMessage(error instanceof Error ? error.message : "We could not submit your enquiry. Please try WhatsApp.");
    }
  }
  const labels = locale === "en";
  return <form className="form-card" onSubmit={submit}>
    <div className="form-grid">
      <div className="field"><label htmlFor="full_name">{labels ? "Full name *" : "الاسم الكامل *"}</label><input id="full_name" name="full_name" required autoComplete="name" placeholder={labels ? "Your full name" : "اسمك الكامل"} /></div>
      <div className="field"><label htmlFor="company">{labels ? "Company" : "الشركة"}</label><input id="company" name="company" autoComplete="organization" placeholder={labels ? "Company name" : "اسم الشركة"} /></div>
      <div className="field"><label htmlFor="email">{labels ? "Work email *" : "البريد الإلكتروني *"}</label><input id="email" name="email" type="email" required autoComplete="email" placeholder="name@company.com" /></div>
      <div className="field"><label htmlFor="phone">{labels ? "Phone / WhatsApp *" : "الهاتف / واتساب *"}</label><input id="phone" name="phone" type="tel" required autoComplete="tel" placeholder="+974" /></div>
      <div className="field field--full"><label htmlFor="enquiry_type">{labels ? "How can we help? *" : "كيف يمكننا مساعدتك؟ *"}</label>
        <select id="enquiry_type" name="enquiry_type" required value={type} onChange={(event) => setType(event.target.value)}>
          <option value="general">{labels ? "General business enquiry" : "استفسار عام"}</option>
          <option value="quotation">{labels ? "Bulk / business quotation" : "عرض سعر تجاري / بالجملة"}</option>
          <option value="supplier">{labels ? "Become a supplier" : "سجل كمورد"}</option>
          <option value="event">{labels ? "Venue or event booking" : "حجز قاعة أو فعالية"}</option>
          <option value="consultation">{labels ? "Business consultation" : "استشارة أعمال"}</option>
          <option value="knowcents">{labels ? "Knowcents early access" : "الوصول المبكر إلى Knowcents"}</option>
        </select>
      </div>
      <div className="field field--full"><label htmlFor="message">{labels ? "Tell us what you need *" : "أخبرنا باحتياجك *"}</label><textarea id="message" name="message" required minLength={10} placeholder={labels ? "Product, quantity, timeline, location or project details..." : "المنتج أو الكمية أو الموعد أو الموقع أو تفاصيل المشروع..."} /></div>
      <div className="field field--full"><label><input type="checkbox" required name="consent" value="true" style={{width:"auto",marginInlineEnd:10}} />{labels ? "I agree to the privacy policy and to being contacted about this enquiry." : "أوافق على سياسة الخصوصية وعلى التواصل معي بشأن هذا الاستفسار."}</label></div>
      <input type="hidden" name="locale" value={locale} />
      <div className="field--full"><button className="button" type="submit" disabled={state === "submitting"}>{state === "submitting" ? (labels ? "Sending..." : "جارٍ الإرسال...") : (labels ? "Send enquiry" : "إرسال الاستفسار")} →</button></div>
    </div>
    {message && <div className="form-status" role="status">{message}</div>}
  </form>;
}
