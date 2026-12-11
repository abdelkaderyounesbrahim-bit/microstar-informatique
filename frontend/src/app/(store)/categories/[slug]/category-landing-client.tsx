"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import Image from "next/image";
import { api } from "@/lib/api";
import { onCatalogImageError } from "@/lib/image-fallback";
import { useLocale } from "@/providers/locale-provider";
import { ProductGrid } from "@/components/store/product-grid";
import type { Category, Product } from "@/types";

type Data = { category: Category; items: Product[] };
export default function CategoryLandingClient({ slug }: { slug: string }) {
  const { locale, tKey } = useLocale();
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { const controller = new AbortController(); setError(""); api<Data>(`/public/categories/${encodeURIComponent(slug)}?lang=${locale}`, { signal: controller.signal }).then(setData).catch((e: unknown) => { if (!(e instanceof DOMException && e.name === "AbortError")) setError(tKey("store.categories.detail.category_landing_client.could_not_load_category")); }); return () => controller.abort(); }, [slug, locale, tKey]);
  if (error) return <section className="section"><div className="container"><div className="notice notice-error">{error}</div><Link className="btn btn-outline" href="/products">{tKey("store.brands.detail.brand_landing_client.all_products")}</Link></div></section>;
  if (!data) return <section className="section"><div className="container empty-state">{tKey("store.categories.detail.category_landing_client.loading_category")}</div></section>;
  return <section className="section category-landing-page"><div className="container">
    <div className="breadcrumbs"><Link href="/">{tKey("store.blog.detail.blog_article_client.home")}</Link> / <Link href="/products">{tKey("store.brands.detail.brand_landing_client.products")}</Link> / {data.category.name}</div>
    <header className="landing-hero landing-category-hero">{data.category.image_path && <Image src={data.category.image_path} alt={data.category.name} width={520} height={320} unoptimized priority onError={onCatalogImageError} />}<div><span className="eyebrow">MICROSTAR · {tKey("store.eyebrow.category")}</span><h1>{data.category.name}</h1><p>{data.category.description || tKey("store.categories.detail.category_landing_client.explore_products_in_this_category")}</p><span className="landing-count">{data.items.length} {tKey("store.categories.detail.category_landing_client.products_shown")}</span></div></header>
    <ProductGrid products={data.items} empty={tKey("store.categories.detail.category_landing_client.no_products_in_this_category")} />
  </div></section>;
}
