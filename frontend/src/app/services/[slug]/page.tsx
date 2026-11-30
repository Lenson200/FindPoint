import { notFound } from "next/navigation";
import { services } from "@/lib/content";
import { ServicePage } from "./view";

export function generateStaticParams() { return services.map(({slug})=>({slug})); }
export async function generateMetadata({ params }: {params: Promise<{slug:string}>}) {
  const {slug}=await params; const service=services.find((item)=>item.slug===slug);
  return service ? { title: service.en.title, description: service.en.description } : {};
}
export default async function Page({params}:{params:Promise<{slug:string}>}) {
  const {slug}=await params; const service=services.find((item)=>item.slug===slug);
  if(!service) notFound();
  return <ServicePage service={service} />;
}
