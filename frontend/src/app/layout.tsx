import type { Metadata } from "next";
import Script from "next/script";
import { LocaleProvider } from "@/components/LocaleProvider";
import { Header } from "@/components/Header";
import { Footer } from "@/components/Footer";
import { ErrorReporter } from "@/components/ErrorReporter";
import "./globals.css";

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || "https://www.findpointco.com";
export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: { default: "Find Point Trading & Services | Qatar", template: "%s | Find Point Qatar" },
  description: "Find Point Trading & Services connects Qatar businesses with wholesale supply, strategic sourcing, events, venues and management consultancy.",
  keywords: ["Find Point Qatar", "trading company Qatar", "wholesale Qatar", "coffee wholesale Doha", "event services Qatar", "management consultancy Qatar", "B2B Qatar"],
  alternates: { canonical: "/", languages: { en: "/", ar: "/?lang=ar" } },
  openGraph: {
    title: "Find Point Trading & Services",
    description: "One dependable partner for trading, wholesale, sourcing, events and consultancy in Qatar.",
    url: siteUrl,
    siteName: "Find Point Trading & Services",
    locale: "en_QA",
    type: "website",
    images: [{ url: "/logo.png", width: 1200, height: 630, alt: "Find Point Trading & Services" }],
  },
  robots: { index: true, follow: true },
  icons: { icon: "/logo-mark.png" },
};

const organization = {
  "@context": "https://schema.org",
  "@type": "Organization",
  name: "Find Point Trading & Services",
  url: siteUrl,
  logo: `${siteUrl}/logo.png`,
  areaServed: { "@type": "Country", name: "Qatar" },
  address: { "@type": "PostalAddress", addressLocality: "Doha", addressCountry: "QA" },
  knowsAbout: ["Wholesale distribution", "Strategic sourcing", "Coffee and tea", "Fresh produce", "Event services", "Management consultancy"],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  const gaId = process.env.NEXT_PUBLIC_GA_ID;
  return (
    <html lang="en">
      <body>
        <ErrorReporter />
        {gaId && <>
          <Script src={`https://www.googletagmanager.com/gtag/js?id=${gaId}`} strategy="afterInteractive" />
          <Script id="google-analytics" strategy="afterInteractive">{`window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag('js',new Date());gtag('config','${gaId}');`}</Script>
        </>}
        <Script id="organization-schema" type="application/ld+json">{JSON.stringify(organization)}</Script>
        <LocaleProvider><Header />{children}<Footer /></LocaleProvider>
      </body>
    </html>
  );
}
