import type { Metadata } from "next";
import CategoryLandingClient from "./category-landing-client";
export const dynamic = "force-dynamic";
const siteBase = (process.env.NEXT_PUBLIC_SITE_URL || "http://127.0.0.1:3000").replace(/\/$/, "");
const backendBase = (process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
type Landing = { category: { name: string; slug: string; description: string; image_path: string } };
export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  try { const res = await fetch(`${backendBase}/api/v1/public/categories/${encodeURIComponent(slug)}?lang=en`, { cache: "no-store" }); if (!res.ok) return { title: "Category not found", robots: { index: false, follow: false } }; const data = await res.json() as Landing; const c = data.category; const title = `${c.name} in Tiaret | MICROSTAR`; const description = c.description || `Discover ${c.name} at MICROSTAR INFORMATIQUE in Tiaret.`; const url = `${siteBase}/categories/${c.slug}`; const image = c.image_path?.startsWith("http") ? c.image_path : c.image_path ? `${siteBase}${c.image_path}` : `${siteBase}/logo.svg`; return { title, description, alternates: { canonical: url }, openGraph: { type: "website", title, description, url, images: [{ url: image }] } }; } catch { return { title: "MICROSTAR category" }; }
}
export default async function CategoryLandingPage({ params }: { params: Promise<{ slug: string }> }) { const { slug } = await params; return <CategoryLandingClient slug={slug} />; }
