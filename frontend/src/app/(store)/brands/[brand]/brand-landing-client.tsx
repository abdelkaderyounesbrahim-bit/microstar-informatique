"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { useLocale } from "@/providers/locale-provider";
import { ProductGrid } from "@/components/store/product-grid";
import type { Product } from "@/types";
type Data = { brand: string; items: Product[] };
export default function BrandLandingClient({ brand }: { brand: string }) {
  const { locale, tKey } = useLocale(); const [data, setData] = useState<Data | null>(null); const [error, setError] = useState("");
  useEffect(() => { const controller = new AbortController(); api<Data>(`/public/brands/${encodeURIComponent(brand)}?lang=${locale}`, { signal: controller.signal }).then(setData).catch((e: unknown) => { if (!(e instanceof DOMException && e.name === "AbortError")) setError(tKey("store.brands.detail.brand_landing_client.could_not_load_this_brand")); }); return () => controller.abort(); }, [brand, locale, tKey]);
  if (error) return <section className="section"><div className="container"><div className="notice notice-error">{error}</div><Link href="/products" className="btn btn-outline">{tKey("store.brands.detail.brand_landing_client.all_products")}</Link></div></section>;
  if (!data) return <section className="section"><div className="container empty-state">{tKey("store.brands.detail.brand_landing_client.loading")}</div></section>;
  return <section className="section"><div className="container"><div className="breadcrumbs"><Link href="/">{tKey("store.blog.detail.blog_article_client.home")}</Link> / <Link href="/products">{tKey("store.brands.detail.brand_landing_client.products")}</Link> / {data.brand}</div><header className="landing-hero landing-brand-hero"><span className="brand-landing-mark">{data.brand.slice(0, 1).toUpperCase()}</span><div><span className="eyebrow">MICROSTAR · {tKey("store.eyebrow.brand")}</span><h1>{data.brand}</h1><p>{tKey("store.brands.detail.brand_landing_client.explore_this_brand_at_microstar")}</p></div></header><ProductGrid products={data.items} empty={tKey("store.brands.detail.brand_landing_client.no_active_products_for_this")} /></div></section>;
}
