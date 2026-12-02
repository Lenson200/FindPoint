import type { MetadataRoute } from "next";
import { services } from "@/lib/content";
export default function sitemap(): MetadataRoute.Sitemap {
  const base = process.env.NEXT_PUBLIC_SITE_URL || "https://www.findpointco.com";
  const pages = ["", "/about", "/wholesale", "/contact", "/portals", "/privacy", "/terms"];
  return [...pages.map((path)=>({url:`${base}${path}`,lastModified:new Date(),changeFrequency:"monthly" as const,priority:path===""?1:0.8})),...services.map((service)=>({url:`${base}/services/${service.slug}`,lastModified:new Date(),changeFrequency:"monthly" as const,priority:0.9}))];
}
