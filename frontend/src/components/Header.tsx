"use client";

import Link from "next/link";
import { Menu, X } from "lucide-react";
import { useState } from "react";
import { useLocale } from "./LocaleProvider";
import { copy } from "@/lib/content";
import { Logo } from "./Logo";

export function Header() {
  const { locale, toggle } = useLocale();
  const [open, setOpen] = useState(false);
  const t = copy[locale];
  const links = ["/", "/#services", "/wholesale", "/about", "/contact"];
  return (
    <header className="site-header">
      <div className="container header-inner">
        <Link href="/" className="brand" aria-label="Find Point home"><Logo /></Link>
        <nav className={`main-nav ${open ? "is-open" : ""}`} aria-label="Main navigation">
          {links.map((href, index) => <Link key={href} href={href} onClick={() => setOpen(false)}>{t.nav[index]}</Link>)}
          <Link href="/portals" className="portal-link" onClick={() => setOpen(false)}>{locale === "en" ? "Portals" : "البوابات"}</Link>
        </nav>
        <div className="header-actions">
          <button className="language-switch" onClick={toggle} aria-label="Switch language">{locale === "en" ? "عربي" : "EN"}</button>
          <Link href="/contact?type=quotation" className="button button--sm">{t.getQuote}</Link>
          <button className="menu-button" onClick={() => setOpen(!open)} aria-label="Toggle menu">{open ? <X /> : <Menu />}</button>
        </div>
      </div>
    </header>
  );
}
