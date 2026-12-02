"use client";
import { MessageCircle } from "lucide-react";
import { useLocale } from "./LocaleProvider";

export function WhatsApp() {
  const { locale } = useLocale();
  const number = process.env.NEXT_PUBLIC_WHATSAPP_NUMBER || "97450419367";
  return <a className="floating-whatsapp" href={`https://wa.me/${number}?text=${encodeURIComponent(locale === "en" ? "Hello Find Point, I would like to make an enquiry." : "مرحباً فايند بوينت، أرغب في تقديم استفسار.")}`} target="_blank" rel="noreferrer" aria-label="Contact on WhatsApp"><MessageCircle /></a>;
}
