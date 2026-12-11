"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { Icon } from "@/components/ui/icon";
import { useLocale } from "@/providers/locale-provider";
import { LanguagePicker } from "@/components/layout/language-picker";

type SearchSuggestion = {
  id: number;
  name: string;
  brand: string;
  slug: string;
  price: string;
};

type SuggestionsResponse = { items?: SearchSuggestion[] };

const SEARCH_HISTORY_KEY = "microstar-search-history";

function saveSearchHistory(term: string) {
  try {
    const stored: unknown = JSON.parse(localStorage.getItem(SEARCH_HISTORY_KEY) || "[]");
    const history = Array.isArray(stored)
      ? stored.filter((item): item is string => typeof item === "string")
      : [];
    localStorage.setItem(
      SEARCH_HISTORY_KEY,
      JSON.stringify([term, ...history.filter((item) => item !== term)].slice(0, 6)),
    );
  } catch {
    // Searching must continue when browser storage is unavailable.
  }
}

export function StoreHeader({ cartCount }: { cartCount: number }) {
  const { locale, tKey } = useLocale();
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [suggestions, setSuggestions] = useState<SearchSuggestion[]>([]);
  const [searchOpen, setSearchOpen] = useState(false);

  useEffect(() => {
    const term = query.trim();
    if (term.length < 2) {
      setSuggestions([]);
      return;
    }

    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      fetch(`/api/v1/public/search-suggestions?q=${encodeURIComponent(term)}&lang=${locale}`, {
        signal: controller.signal,
        headers: { Accept: "application/json" },
        cache: "no-store",
      })
        .then(async (response) => {
          if (!response.ok) return { items: [] } satisfies SuggestionsResponse;
          return (await response.json()) as SuggestionsResponse;
        })
        .then((data) => setSuggestions(Array.isArray(data.items) ? data.items : []))
        .catch((error: unknown) => {
          if (error instanceof DOMException && error.name === "AbortError") return;
          setSuggestions([]);
        });
    }, 220);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [query, locale]);

  const onSearch = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const term = query.trim();
    if (term) saveSearchHistory(term);
    setSearchOpen(false);
    setMobileNavOpen(false);
    router.push(`/products${term ? `?q=${encodeURIComponent(term)}` : ""}`);
  };

  const closeMobileNav = () => setMobileNavOpen(false);

  return (
    <header className="store-header">
      <div className="container store-header-main">
        <Link href="/" aria-label="MICROSTAR" className="store-brand" onClick={closeMobileNav}>
          <Image
            src="/logo.svg"
            alt="MICROSTAR INFORMATIQUE"
            width={390}
            height={112}
            priority
            className="store-logo"
          />
        </Link>

        <form className="store-search" onSubmit={onSearch} role="search">
          <Icon name="search" size={18} className="text-muted" />
          <div className="store-search-input-wrap">
            <input
              value={query}
              onFocus={() => setSearchOpen(true)}
              onBlur={() => window.setTimeout(() => setSearchOpen(false), 220)}
              onChange={(event) => setQuery(event.target.value)}
              placeholder={tKey("layout.store_header.search_for_a_product_brand")}
              aria-label={tKey("layout.store_header.search_products")}
              aria-expanded={searchOpen && suggestions.length > 0}
              aria-autocomplete="list"
              autoComplete="off"
            />
            {searchOpen && suggestions.length > 0 && (
              <div className="search-suggestions" role="listbox">
                {suggestions.map((item) => (
                  <Link
                    key={item.id}
                    href={`/product/${item.slug}`}
                    role="option"
                    aria-selected={false}
                    onMouseDown={(event) => event.preventDefault()}
                    onClick={() => setSearchOpen(false)}
                  >
                    <span>
                      <strong>{item.name}</strong>
                      <small>{item.brand}</small>
                    </span>
                    <b>{Number(item.price).toLocaleString("fr-DZ")} DZD</b>
                  </Link>
                ))}
              </div>
            )}
          </div>
          <button className="store-search-submit" type="submit">
            {tKey("layout.store_header.search")}
          </button>
        </form>

        <div className="header-actions">
<LanguagePicker compact />
          <Link href="/cart" className="header-action cart-action" onClick={closeMobileNav}>
            <Icon name="bag" size={18} />
            <span className="action-label">{tKey("layout.store_header.cart")}</span>
            {cartCount > 0 && <span className="cart-count" aria-label={`${cartCount}`}>{cartCount > 99 ? "99+" : cartCount}</span>}
          </Link>
          <button
            type="button"
            className="header-action mobile-menu-toggle"
            onClick={() => setMobileNavOpen((open) => !open)}
            aria-expanded={mobileNavOpen}
            aria-controls="store-primary-navigation"
            aria-label={tKey("layout.store_header.menu")}
          >
            <Icon name={mobileNavOpen ? "close" : "menu"} />
          </button>
        </div>
      </div>

      <nav
        id="store-primary-navigation"
        className={`store-nav ${mobileNavOpen ? "is-open" : ""}`}
        aria-label={tKey("layout.store_header.main_menu")}
      >
        <div className="container store-nav-inner">
          <Link href="/" onClick={closeMobileNav}>{tKey("store.blog.detail.blog_article_client.home")}</Link>
          <Link href="/products" onClick={closeMobileNav}>{tKey("store.brands.detail.brand_landing_client.products")}</Link>
          <Link href="/promotions" onClick={closeMobileNav}>{tKey("layout.store_header.deals")}</Link>
          <Link href="/campaigns" onClick={closeMobileNav}>{tKey("layout.store_header.campaigns")}</Link>
          <Link href="/bundles" onClick={closeMobileNav}>{tKey("layout.store_header.bundles")}</Link>
          <Link href="/blog" onClick={closeMobileNav}>{tKey("store.blog.detail.blog_article_client.blog")}</Link>
          <a href="/#contact" onClick={closeMobileNav}>{tKey("layout.store_header.contact")}</a>
        </div>
      </nav>

    </header>
  );
}
