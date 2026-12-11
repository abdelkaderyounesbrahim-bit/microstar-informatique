import type { Metadata } from "next";
import BrandLandingClient from "./brand-landing-client";
export const dynamic = "force-dynamic";
const siteBase = (process.env.NEXT_PUBLIC_SITE_URL || "http://127.0.0.1:3000").replace(/\/$/, "");
const backendBase = (process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
export async function generateMetadata({ params }: { params: Promise<{ brand: string }> }): Promise<Metadata> { const { brand } = await params; const name = decodeURIComponent(brand); const title = `${name} à Tiaret | MICROSTAR`; const description = `Découvrez les produits ${name} disponibles chez MICROSTAR INFORMATIQUE à Tiaret.`; const url = `${siteBase}/brands/${encodeURIComponent(name)}`; return { title, description, alternates: { canonical: url }, openGraph: { title, description, url, type: "website" } }; }
export default async function BrandLandingPage({ params }: { params: Promise<{ brand: string }> }) { const { brand } = await params; return <BrandLandingClient brand={decodeURIComponent(brand)} />; }
