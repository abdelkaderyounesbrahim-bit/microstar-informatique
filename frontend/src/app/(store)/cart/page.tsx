"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Icon } from "@/components/ui/icon";
import { api } from "@/lib/api";
import { dzd } from "@/lib/format";
import { useLocale } from "@/providers/locale-provider";
import type { Cart } from "@/types";

export default function CartPage() {
  const { tKey } = useLocale();
  const [cart, setCart] = useState<Cart | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    api<Cart>("/cart", { signal: controller.signal }).then(setCart).catch(() => {
      if (!controller.signal.aborted) setError(tKey("store.cart.could_not_load_your_cart"));
    }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [tKey]);

  const updateCart = (nextCart: Cart) => {
    setCart(nextCart);
    window.dispatchEvent(new CustomEvent("microstar-cart-updated", { detail: nextCart.count }));
  };

  const mutate = async (kind: "product" | "bundle", id: number, action: "PATCH" | "DELETE", quantity?: number) => {
    const key = `${kind}-${id}`;
    setBusyId(key); setError("");
    try {
      const path = kind === "product" ? `/cart/items/${id}` : `/cart/bundles/${id}`;
      const next = await api<Cart>(path, { method: action, ...(action === "PATCH" ? { body: JSON.stringify({ quantity }) } : {}) });
      updateCart(next);
    } catch { setError(tKey("store.cart.could_not_update_the_cart")); }
    finally { setBusyId(null); }
  };

  const hasItems = Boolean(cart && (cart.items.length || cart.bundles.length));

  return <section className="section"><div className="container">
    <div className="page-title-row"><div><span className="eyebrow">MICROSTAR / {tKey("store.eyebrow.cart")}</span><h1>{tKey("store.cart.your_cart")}</h1><p>{tKey("store.cart.review_products_bundles_and_quantities")}</p></div></div>
    {error && <div className="notice notice-error">{error}</div>}
    {loading ? <div className="empty-state">{tKey("store.cart.loading_cart")}</div> : hasItems && cart ? <div className="cart-layout">
      <div className="cart-lines">
        {cart.items.map((line) => {
          const key = `product-${line.product.id}`; const busy = busyId === key;
          return <article className="cart-line surface" key={key}>
            <div className="cart-line-name"><strong>{line.product.name}</strong><small>{line.product.brand}</small></div>
            <div className="cart-line-price">{dzd(line.unit_price)} دج</div>
            <div className="quantity-control"><button type="button" disabled={busy || line.quantity <= 1} onClick={() => mutate("product", line.product.id, "PATCH", line.quantity - 1)}>−</button><strong>{line.quantity}</strong><button type="button" disabled={busy || line.quantity >= 99} onClick={() => mutate("product", line.product.id, "PATCH", line.quantity + 1)}>+</button></div>
            <strong className="cart-line-total">{dzd(line.line_total)} دج</strong>
            <button type="button" className="icon-button danger" disabled={busy} aria-label={tKey("store.cart.remove")} onClick={() => mutate("product", line.product.id, "DELETE")}><Icon name="trash" /></button>
          </article>;
        })}
        {cart.bundles.map((line) => {
          const key = `bundle-${line.bundle.id}`; const busy = busyId === key;
          return <article className="cart-line cart-bundle-line surface" key={key}>
            <div className="cart-line-name"><strong dir="rtl" lang="ar"><Icon name="package" size={15} /> {line.bundle.title}</strong><small>{line.bundle.products.map((product) => product.name).join(" + ")}</small></div>
            <div className="cart-line-price">{dzd(line.unit_price)} دج <small>{tKey("store.cart.per_bundle")}</small></div>
            <div className="quantity-control"><button type="button" disabled={busy || line.quantity <= 1} onClick={() => mutate("bundle", line.bundle.id, "PATCH", line.quantity - 1)}>−</button><strong>{line.quantity}</strong><button type="button" disabled={busy || line.quantity >= 99} onClick={() => mutate("bundle", line.bundle.id, "PATCH", line.quantity + 1)}>+</button></div>
            <strong className="cart-line-total">{dzd(line.line_total)} دج</strong>
            <button type="button" className="icon-button danger" disabled={busy} aria-label={tKey("store.cart.remove")} onClick={() => mutate("bundle", line.bundle.id, "DELETE")}><Icon name="trash" /></button>
          </article>;
        })}
      </div>
      <aside className="summary-card surface"><h2>{tKey("store.cart.order_summary")}</h2><div className="summary-row"><span>{tKey("store.cart.items")}</span><strong>{cart.count}</strong></div><div className="summary-row total"><span>{tKey("store.cart.products_total")}</span><strong>{dzd(cart.total)} دج</strong></div><div className="delivery-note">{tKey("store.cart.this_total_includes_products_and")}</div><Link className="btn btn-teal w-full" href="/checkout">{tKey("store.cart.proceed_to_checkout")}</Link><Link className="text-link" href="/products">{tKey("store.cart.continue_shopping")}</Link></aside>
    </div> : <div className="empty-state"><Icon name="bag" size={32} /><h2>{tKey("store.cart.your_cart_is_empty")}</h2><Link href="/products" className="btn btn-teal">{tKey("store.cart.browse_products")}</Link></div>}
  </div></section>;
}
