"use client";

import Link from "next/link";
import { useState } from "react";
import { useLocale } from "@/components/LocaleProvider";
import { reportClientError } from "@/lib/error-reporting";

type AccountResponse = {
  detail?: string;
  errors?: Record<string, string[]>;
  approval_status?: string;
  linked_quotations?: number;
  dashboard_url?: string;
};

export default function Account() {
  const { locale } = useLocale();
  const en = locale === "en";
  const [mode, setMode] = useState<"login" | "register">("login");
  const [status, setStatus] = useState("");
  const [dashboardUrl, setDashboardUrl] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setStatus("");
    setDashboardUrl("");
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    const endpoint = mode === "register" ? "accounts/register/" : "accounts/login/";

    try {
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1"}/${endpoint}`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify(values),
        }
      );
      const body = (await response.json()) as AccountResponse;
      if (!response.ok) {
        const errors = body.errors
          ? Object.values(body.errors).flat().join(" ")
          : body.detail;
        throw new Error(errors || "The request could not be completed.");
      }
      setStatus(
        body.detail ||
          (body.approval_status === "pending"
            ? "Your customer request is awaiting approval."
            : "Sign in successful. Your customer account is ready.")
      );
      setDashboardUrl(body.dashboard_url || "/customer/preorders/my-quotations/");
      form.reset();
    } catch (error) {
      reportClientError("account-signin");
      setStatus(error instanceof Error ? error.message : "The request could not be completed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <title>{en ? "Customer Account | Find Point" : "حساب العميل | فايند بوينت"}</title>
      <meta name="robots" content="noindex,follow" />
      <section className="page-hero">
        <div className="container">
          <div className="breadcrumb">
            {en ? "Business portal" : "بوابة الأعمال"} / {en ? "Customer account" : "حساب العميل"}
          </div>
          <h1>{en ? "Your customer account." : "حسابك كعميل."}</h1>
          <p className="lead">
            {en
              ? "Sign in or request customer access. Quotations created with the same email are linked automatically."
              : "سجل الدخول أو اطلب الوصول كعميل. يتم ربط عروض الأسعار المرتبطة بالبريد نفسه تلقائياً."}
          </p>
        </div>
      </section>
      <section className="section">
        <div className="container" style={{ maxWidth: 720 }}>
          <div className="account-mode-tabs" role="tablist" aria-label="Customer account action">
            <button className={mode === "login" ? "active" : ""} onClick={() => setMode("login")} type="button">
              {en ? "Sign in" : "تسجيل الدخول"}
            </button>
            <button className={mode === "register" ? "active" : ""} onClick={() => setMode("register")} type="button">
              {en ? "Become a customer" : "كن عميلاً"}
            </button>
          </div>
          <form className="form-card" onSubmit={submit}>
            {mode === "register" && (
              <>
                <div className="form-grid">
                  <div className="field">
                    <label htmlFor="first_name">{en ? "First name" : "الاسم الأول"}</label>
                    <input id="first_name" name="first_name" autoComplete="given-name" required />
                  </div>
                  <div className="field">
                    <label htmlFor="last_name">{en ? "Last name" : "اسم العائلة"}</label>
                    <input id="last_name" name="last_name" autoComplete="family-name" required />
                  </div>
                  <div className="field">
                    <label htmlFor="username">{en ? "Username" : "اسم المستخدم"}</label>
                    <input id="username" name="username" autoComplete="username" required />
                  </div>
                  <div className="field">
                    <label htmlFor="company">{en ? "Company" : "الشركة"}</label>
                    <input id="company" name="company" autoComplete="organization" required />
                  </div>
                  <div className="field">
                    <label htmlFor="phone">{en ? "Phone" : "الهاتف"}</label>
                    <input id="phone" name="phone" type="tel" autoComplete="tel" required />
                  </div>
                  <div className="field">
                    <label htmlFor="account_type">{en ? "Customer type" : "نوع العميل"}</label>
                    <select id="account_type" name="account_type" defaultValue="wholesale">
                      <option value="wholesale">Wholesale customer</option>
                      <option value="business">Business customer</option>
                      <option value="retail">Retail customer</option>
                    </select>
                  </div>
                </div>
                <div className="field field--full" style={{ marginTop: 18 }}>
                  <label htmlFor="address">{en ? "Business/delivery address" : "عنوان العمل / التوصيل"}</label>
                  <textarea id="address" name="address" autoComplete="street-address" required />
                </div>
              </>
            )}
            <div className="field" style={{ marginTop: mode === "register" ? 18 : 0 }}>
              <label htmlFor="email">{en ? "Work email" : "بريد العمل"}</label>
              <input id="email" name={mode === "login" ? "email" : "email"} type="email" autoComplete="email" required />
            </div>
            <div className="field" style={{ marginTop: 18 }}>
              <label htmlFor="password">{en ? "Password" : "كلمة المرور"}</label>
              <input id="password" name="password" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} minLength={8} required />
            </div>
            <button className="button" style={{ marginTop: 25 }} disabled={busy}>
              {busy ? "Please wait..." : mode === "login" ? (en ? "Sign in" : "تسجيل الدخول") : (en ? "Submit for approval" : "إرسال للموافقة")}
            </button>
            {status && <div className="form-status">{status}</div>}
            {dashboardUrl && <p><a className="button" href={dashboardUrl}>Open my quotation dashboard</a></p>}
            <p className="muted">
              {mode === "login" ? "New to Find Point? Use “Become a customer” above." : "An administrator will review your account request. Existing quotations remain linked while it is pending."}
            </p>
            <p className="muted">Need general help? <Link className="text-link" href="/contact?type=general">Contact Find Point</Link></p>
          </form>
        </div>
      </section>
    </main>
  );
}
