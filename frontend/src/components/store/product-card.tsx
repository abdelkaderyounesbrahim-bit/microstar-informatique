"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { api } from "@/lib/api";
import { dzd } from "@/lib/format";
import { useLocale } from "@/providers/locale-provider";
import type { Product } from "@/types";
import { onCatalogImageError } from "@/lib/image-fallback";

type CartMutationResult = { count: number };

export function ProductCard({ product }: { product: Product }) {
  const { tKey } = useLocale();
  const [busy, setBusy] = useState(false);
  const [added, setAdded] = useState(false);
  const [error, setError] = useState("");
  const [quickView, setQuickView] = useState(false);

  useEffect(() => {
    if (!quickView) return;
    const onKeyDown = (event: KeyboardEvent) => { if (event.key === "Escape") setQuickView(false); };
    const oldOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKeyDown);
    return () => { document.body.style.overflow = oldOverflow; window.removeEventListener("keydown", onKeyDown); };
  }, [quickView]);

  const addToCart = async () => {
    if (busy) return;
    setBusy(true); setError(""); setAdded(false);
    try {
      const result = await api<CartMutationResult>("/cart/items", {
        method: "POST", body: JSON.stringify({ product_id: product.id, quantity: 1 }),
      });
      window.dispatchEvent(new CustomEvent("microstar-cart-updated", { detail: result.count }));
      setAdded(true); window.setTimeout(() => setAdded(false), 1600);
    } catch {
      setError(tKey("store.components.product_card.could_not_add_the_product"));
    } finally { setBusy(false); }
  };

  const saving = product.compare_at_price ? Math.max(0, Number(product.compare_at_price) - Number(product.price)) : 0;
  const discountLabel = product.applied_offer_type === "fixed" && product.applied_offer_value
    ? `-${dzd(product.applied_offer_value)} دج`
    : product.applied_offer_type === "percent" && product.applied_offer_value
      ? `-${Number(product.applied_offer_value).toLocaleString("fr-DZ")}%`
      : product.discount_percent > 0 ? `-${product.discount_percent}%` : "";

  return (
    <>
      <article className="product-card product-card-dynamic">
        <div className="product-image-wrap">
          <Link href={`/product/${product.slug}`} className="product-image" aria-label={product.name}>
            {product.is_discounted && discountLabel && <span className="product-badge">{discountLabel}</span>}
            {product.view_count > 0 && <span className="product-view-chip"><Icon name="eye" size={12} /> {product.view_count.toLocaleString()}</span>}
            <Image src={product.image_url || "/product-placeholder.svg"} alt={product.name} width={600} height={600} sizes="(max-width: 760px) 48vw, (max-width: 1200px) 30vw, 240px" className="product-card-image" loading="lazy" unoptimized onError={onCatalogImageError} />
          </Link>
        </div>
        <div className="product-info">
          <span className="product-brand">{product.brand || "MICROSTAR"}</span>
          <Link className="product-name" href={`/product/${product.slug}`}>{product.name}</Link>
          <button className="quick-view-trigger" type="button" onClick={() => setQuickView(true)} aria-label={tKey("store.components.product_card.quick_view")}>
            <Icon name="eye" size={15} /><span>{tKey("store.components.product_card.quick_view")}</span>
          </button>
          {product.short_description && <p className="product-desc">{product.short_description}</p>}
          <div className="product-prices"><strong className="product-price">{dzd(product.price)} دج</strong>{product.compare_at_price && <span className="product-old-price">{dzd(product.compare_at_price)} دج</span>}</div>
          {saving > 0 && <small className="product-saving">{tKey("store.components.product_card.you_save")} {dzd(saving)} دج</small>}
        </div>
        <div className="product-card-footer">
          <Button variant="teal" className="w-full" disabled={busy} onClick={addToCart}>
            <Icon name="bag" size={15} />
            {busy ? tKey("store.product.detail.product_detail_client.adding") : added ? tKey("store.components.product_card.added_to_cart") : tKey("store.product.detail.product_detail_client.add_to_cart")}
          </Button>
          {error && <small className="notice notice-error">{error}</small>}
        </div>
      </article>

      {quickView && (
        <div className="quick-view-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setQuickView(false); }}>
          <section className="quick-view-dialog" role="dialog" aria-modal="true" aria-labelledby={`quick-view-${product.id}`}>
            <button type="button" className="quick-view-close" onClick={() => setQuickView(false)} aria-label={tKey("store.components.product_card.close")}><Icon name="close" /></button>
            <div className="quick-view-image"><Image src={product.image_url || "/product-placeholder.svg"} alt={product.name} width={560} height={420} sizes="(max-width: 760px) 88vw, 420px" unoptimized onError={onCatalogImageError} /></div>
            <div className="quick-view-copy">
              <span className="product-brand">{product.brand || "MICROSTAR"}</span>
              <h2 id={`quick-view-${product.id}`}>{product.name}</h2>
              <p>{product.short_description || product.description || tKey("store.components.product_card.available_at_microstar")}</p>
              {product.sku && <small>SKU: {product.sku}</small>}
              <div className="product-prices"><strong className="product-price">{dzd(product.price)} دج</strong>{product.compare_at_price && <span className="product-old-price">{dzd(product.compare_at_price)} دج</span>}</div>
              {saving > 0 && <small className="product-saving">{tKey("store.components.product_card.you_save")} {dzd(saving)} دج {product.applied_offer_type === "percent" ? `(${Number(product.applied_offer_value || product.discount_percent).toLocaleString("fr-DZ")}%)` : ""}</small>}
              <Button variant="teal" className="w-full" disabled={busy} onClick={addToCart}><Icon name="bag" />{busy ? tKey("store.product.detail.product_detail_client.adding") : tKey("store.product.detail.product_detail_client.add_to_cart")}</Button>
              {error && <small className="notice notice-error">{error}</small>}
              <Link href={`/product/${product.slug}`} className="quick-view-details" onClick={() => setQuickView(false)}>{tKey("store.components.product_card.product_details")} <Icon name="arrow" size={15} /></Link>
            </div>
          </section>
        </div>
      )}
    </>
  );
}
