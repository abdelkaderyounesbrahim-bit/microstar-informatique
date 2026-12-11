"use client";

import { useEffect, useRef, useState } from "react";
import { StoreHeader } from "@/components/layout/store-header";
import { StoreFooter } from "@/components/layout/store-footer";
import { StoreMobileNav } from "@/components/layout/store-mobile-nav";
import { api } from "@/lib/api";
import { useLocale } from "@/providers/locale-provider";

type CartCountResponse = { count: number };

export default function StoreLayout({ children }: { children: React.ReactNode }) {
  const { locale } = useLocale();
  const [cartCount, setCartCount] = useState(0);
  const cartEventReceived = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    api<CartCountResponse>("/cart", { signal: controller.signal })
      .then((data) => {
        // Do not let a slow initial cart request overwrite a newer checkout/cart event.
        if (!cartEventReceived.current) setCartCount(Math.max(0, Number(data.count) || 0));
      })
      .catch(() => undefined);

    const updateCartCount = (event: Event) => {
      const count = (event as CustomEvent<number>).detail;
      if (typeof count === "number" && Number.isFinite(count)) {
        cartEventReceived.current = true;
        setCartCount(Math.max(0, count));
      }
    };
    window.addEventListener("microstar-cart-updated", updateCartCount);

    return () => {
      controller.abort();
      window.removeEventListener("microstar-cart-updated", updateCartCount);
    };
  }, []);

  return (
    <div className="store-shell">
      <StoreHeader cartCount={cartCount} />
      <main className="store-main">{children}</main>
      <StoreFooter locale={locale} />
      <StoreMobileNav cartCount={cartCount} />
    </div>
  );
}
