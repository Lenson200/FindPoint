import type { MetadataRoute } from "next";
export default function robots(): MetadataRoute.Robots {
 const base=process.env.NEXT_PUBLIC_SITE_URL||"https://findpoint.qa";
 return {rules:{userAgent:"*",allow:"/",disallow:["/account","/tracking","/api/"]},sitemap:`${base}/sitemap.xml`,host:base};
}
