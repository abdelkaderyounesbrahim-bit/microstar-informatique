"use client";

import Link from "next/link";
import { Icon } from "@/components/ui/icon";
import { useLocale } from "@/providers/locale-provider";

export function StoreMobileNav({ cartCount }: { cartCount: number }) {
  const { tKey } = useLocale();

  return (
    <nav className="mobile-bottom-nav" aria-label={tKey("layout.store_mobile_nav.main_navigation")}>
      <Link href="/">
        <Icon name="home" />
        <span>{tKey("store.blog.detail.blog_article_client.home")}</span>
      </Link>
      <Link href="/products">
        <Icon name="search" />
        <span>{tKey("store.products.search")}</span>
      </Link>
      <Link href="/#categories">
        <Icon name="grid" />
        <span>{tKey("admin.categories.categories")}</span>
      </Link>
      <Link href="/cart">
        <span className="mobile-cart-icon">
          <Icon name="bag" />
          {cartCount > 0 && <i>{cartCount > 99 ? "99+" : cartCount}</i>}
        </span>
        <span>{tKey("layout.store_header.cart")}</span>
      </Link>
    </nav>
  );
}
