"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { ProductGrid } from "@/components/store/product-grid";
import { useLocale } from "@/providers/locale-provider";
import type { PageResult, Product } from "@/types";

export default function OrdinateurTiaretClient() {
  const { locale, tKey } = useLocale();
  const [data, setData] = useState<PageResult<Product> | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setError(false);
    const terms = locale === "ar" ? ["حاسوب محمول", "portable", "laptop", "ordinateur"] : locale === "en" ? ["laptop", "portable", "notebook", "ordinateur"] : ["portable", "ordinateur", "laptop"];
    void (async () => {
      try {
        for (const term of terms) {
          const result = await api<PageResult<Product>>(`/public/products?q=${encodeURIComponent(term)}&lang=${locale}&page_size=24`, { signal: controller.signal });
          if (result.total > 0 || term === terms[terms.length - 1]) { setData(result); return; }
        }
      } catch (cause) {
        if (!(cause instanceof DOMException && cause.name === "AbortError")) setError(true);
      }
    })();
    return () => controller.abort();
  }, [locale]);

  return (
    <section className="section local-seo-landing">
      <div className="container">
        <nav className="breadcrumbs" aria-label={tKey("store.ordinateurs_portables_tiaret.ordinateur_tiaret_client.breadcrumbs")}>
          <Link href="/">{tKey("store.blog.detail.blog_article_client.home")}</Link> / <Link href="/products">{tKey("store.brands.detail.brand_landing_client.products")}</Link> / {tKey("store.ordinateurs_portables_tiaret.ordinateur_tiaret_client.laptops_in_tiaret")}
        </nav>
        <header className="landing-hero laptop-local-hero">
          <span className="local-hero-icon">⌘</span>
          <div>
            <span className="eyebrow">MICROSTAR INFORMATIQUE · TIARET</span>
            <h1>{tKey("store.ordinateurs_portables_tiaret.ordinateur_tiaret_client.laptops_in_tiaret_2")}</h1>
            <p>{tKey("store.ordinateurs_portables_tiaret.ordinateur_tiaret_client.explore_laptops_available_at_microstar")}</p>
            <Link href="/products" className="btn btn-teal">{tKey("store.brands.detail.brand_landing_client.all_products")}</Link>
          </div>
        </header>
        {error && <div className="notice notice-error" role="alert">{tKey("store.ordinateurs_portables_tiaret.ordinateur_tiaret_client.could_not_load_products_right")}</div>}
        {!data && !error && <div className="empty-state">{tKey("store.ordinateurs_portables_tiaret.ordinateur_tiaret_client.loading_laptops")}</div>}
        {data && <>
          <div className="section-head local-seo-products-head"><div><span className="eyebrow">MICROSTAR · LAPTOPS</span><h2>{tKey("store.ordinateurs_portables_tiaret.ordinateur_tiaret_client.available_laptops")}</h2></div><span className="catalog-count">{data.total} {tKey("store.ordinateurs_portables_tiaret.ordinateur_tiaret_client.products")}</span></div>
          <ProductGrid products={data.items} empty={tKey("store.ordinateurs_portables_tiaret.ordinateur_tiaret_client.no_matching_laptops_right_now")} />
        </>}
      </div>
    </section>
  );
}
