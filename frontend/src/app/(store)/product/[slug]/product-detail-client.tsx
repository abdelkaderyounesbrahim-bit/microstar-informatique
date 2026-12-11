"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Product } from "@/types";
import { onCatalogImageError } from "@/lib/image-fallback";
import { serializeJsonLd } from "@/lib/seo";
import { useLocale } from "@/providers/locale-provider";
import { dzd } from "@/lib/format";
import { ProductGrid } from "@/components/store/product-grid";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";

type Detail = { product: Product; related: Product[]; complementary: Product[]; applied_offer: unknown };

export default function ProductDetailClient({ slug }: { slug: string }) {
  const { locale, tKey } = useLocale();
  const [data, setData] = useState<Detail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [quantity, setQuantity] = useState(1);
  const [busy, setBusy] = useState(false);
  const [added, setAdded] = useState(false);
  const [cartError, setCartError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    setData(null);
    api<Detail>(`/public/products/${encodeURIComponent(slug)}?lang=${locale}`, { signal: controller.signal })
      .then(setData)
      .catch((cause: unknown) => {
        if (cause instanceof DOMException && cause.name === "AbortError") return;
        setError(tKey("store.product.detail.product_detail_client.we_could_not_find_the"));
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [slug, locale, tKey]);

  const add = async () => {
    if (!data || busy) return;
    setBusy(true);
    setCartError("");
    try {
      const cart = await api<{ count: number }>("/cart/items", {
        method: "POST",
        body: JSON.stringify({ product_id: data.product.id, quantity }),
      });
      window.dispatchEvent(new CustomEvent("microstar-cart-updated", { detail: cart.count }));
      setAdded(true);
      window.setTimeout(() => setAdded(false), 1800);
    } catch {
      setCartError(tKey("store.product.detail.product_detail_client.could_not_add_the_product"));
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return <div className="container section"><div className="empty-state" aria-live="polite">{tKey("store.product.detail.product_detail_client.loading_product")}</div></div>;
  }

  if (error || !data) {
    return (
      <section className="section"><div className="container narrow-container">
        <div className="empty-state" role="alert"><Icon name="box" size={32} /><h2>{error || tKey("store.product.detail.product_detail_client.product_unavailable")}</h2><Link href="/products" className="btn btn-teal">{tKey("store.product.detail.product_detail_client.back_to_products")}</Link></div>
      </div></section>
    );
  }

  const product = data.product;
  return (
    <section className="section product-detail-section">
      <div className="container">
        <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: serializeJsonLd({
          "@context": "https://schema.org", "@type": "Product", name: product.name,
          description: product.seo_description || product.short_description || product.description,
          image: product.image_url, sku: product.sku || undefined,
          brand: product.brand ? { "@type": "Brand", name: product.brand } : undefined,
          offers: { "@type": "Offer", url: `${process.env.NEXT_PUBLIC_SITE_URL || "http://127.0.0.1:3000"}/product/${product.slug}`, priceCurrency: "DZD", price: Number(product.price).toFixed(2) },
        }) }} />
        <div className="breadcrumbs"><Link href="/">{tKey("store.blog.detail.blog_article_client.home")}</Link> / <Link href="/products">{tKey("store.brands.detail.brand_landing_client.products")}</Link>{product.category && <> / <Link href={`/categories/${product.category.slug}`}>{product.category.name}</Link></>}{product.brand && <> / <Link href={`/brands/${encodeURIComponent(product.brand)}`}>{product.brand}</Link></>} / {product.name}</div>
        <div className="detail-layout surface">
          <div className="detail-image">
            <Image src={product.image_url || "/product-placeholder.svg"} alt={product.name} width={720} height={560} unoptimized priority onError={onCatalogImageError} />
          </div>
          <div className="detail-copy">
            <span className="product-brand">{product.brand || "MICROSTAR"}</span>
            <h1>{product.name}</h1>
            {product.short_description && <p>{product.short_description}</p>}
            <div className="product-prices detail-prices">
              <strong className="product-price">{dzd(product.price)} دج</strong>
              {product.compare_at_price && <span className="product-old-price">{dzd(product.compare_at_price)} دج</span>}
            </div>
            <p className="delivery-note">{tKey("store.product.detail.product_detail_client.this_is_the_product_price")}</p>
            {product.sku && <p className="detail-meta">SKU: {product.sku}</p>}
            <div className="product-purchase-row">
              <div className="quantity-control" aria-label={tKey("store.product.detail.product_detail_client.quantity")}>
                <button type="button" aria-label={tKey("store.product.detail.product_detail_client.decrease_quantity")} onClick={() => setQuantity((value) => Math.max(1, value - 1))}>−</button>
                <strong>{quantity}</strong>
                <button type="button" aria-label={tKey("store.product.detail.product_detail_client.increase_quantity")} onClick={() => setQuantity((value) => Math.min(99, value + 1))}>+</button>
              </div>
              <Button variant="teal" disabled={busy} onClick={add}>
                <Icon name="bag" size={16} />
                {busy ? tKey("store.product.detail.product_detail_client.adding") : added ? tKey("store.product.detail.product_detail_client.added_to_cart") : tKey("store.product.detail.product_detail_client.add_to_cart")}
              </Button>
            </div>
            {cartError && <div className="notice notice-error" role="alert">{cartError}</div>}
            {product.description && <div className="detail-description"><h2>{tKey("store.product.detail.product_detail_client.description")}</h2><p>{product.description}</p></div>}
          </div>
        </div>
        {data.related.length > 0 && <div className="related-products"><h2>{tKey("store.product.detail.product_detail_client.similar_products")}</h2><ProductGrid products={data.related} /></div>}
        {data.complementary?.length > 0 && <div className="related-products complementary-products"><h2>{tKey("store.product.detail.product_detail_client.you_may_also_need")}</h2><p>{tKey("store.product.detail.product_detail_client.complementary_products_from_the_same")}</p><ProductGrid products={data.complementary} /></div>}
      </div>
    </section>
  );
}
