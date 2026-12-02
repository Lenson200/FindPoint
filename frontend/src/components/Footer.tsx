"use client";

import Link from "next/link";
import { Mail, MapPin, Phone } from "lucide-react";
import { Logo } from "./Logo";
import { useLocale } from "./LocaleProvider";

export function Footer() {
  const { locale } = useLocale();
  return (
    <footer className="site-footer">
      <div className="container footer-grid">
        <div className="footer-brand">
          <Logo />
          <p>{locale === "en" ? "Trading, sourcing, wholesale, events and consultancy—connected by one dependable partner in Qatar." : "التجارة والتوريد والجملة والفعاليات والاستشارات، يجمعها شريك واحد موثوق في قطر."}</p>
          <span className="qatar-mark">Proudly based in Qatar <span>●</span></span>
        </div>
        <div>
          <h3>{locale === "en" ? "Company" : "الشركة"}</h3>
          <Link href="/about">{locale === "en" ? "About Find Point" : "عن فايند بوينت"}</Link>
          <Link href="/#services">{locale === "en" ? "Our services" : "خدماتنا"}</Link>
          <Link href="/wholesale">{locale === "en" ? "Wholesale catalogue" : "دليل الجملة"}</Link>
          <Link href="/portals">{locale === "en" ? "Business portals" : "بوابات الأعمال"}</Link>
        </div>
        <div>
          <h3>{locale === "en" ? "Connect" : "تواصل"}</h3>
          <a href="mailto:info@findpointco.com"><Mail size={16} /> info@findpointco.com</a>
          <a href="mailto:sales@findpointco.com"><Mail size={16} /> sales@findpointco.com</a>
          <a href="mailto:admin@findpointco.com"><Mail size={16} /> admin@findpointco.com</a>
          <a href="mailto:privacy@findpointco.com"><Mail size={16} /> privacy@findpointco.com</a>
          <a href="tel:+97450419367"><Phone size={16} /> +974 5041 9367</a>
          <span><MapPin size={16} /> Doha, State of Qatar</span>
        </div>
        <div>
          <h3>{locale === "en" ? "Legal" : "القانونية"}</h3>
          <Link href="/privacy">{locale === "en" ? "Privacy policy" : "سياسة الخصوصية"}</Link>
          <Link href="/terms">{locale === "en" ? "Terms of use" : "شروط الاستخدام"}</Link>
        </div>
      </div>
      <div className="container footer-bottom"><span>© {new Date().getFullYear()} Find Point Trading & Services. {locale === "en" ? "All rights reserved." : "جميع الحقوق محفوظة."}</span><span>Doha · Qatar</span></div>
    </footer>
  );
}
