"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import type { Category, PageResult, Product } from "@/types";
import { useLocale } from "@/providers/locale-provider";
import { ProductGrid } from "@/components/store/product-grid";
import { Icon } from "@/components/ui/icon";

type Catalog = PageResult<Product> & {
  pages: number;
  categories: Category[];
  brands: string[];
  filters: {
    q: string;
    category: number | null;
    brand: string;
    min_price: string;
    max_price: string;
    sort: string;
    sale: boolean;
  };
};

type CatalogFilters = {
  query: string;
  category: string;
  brand: string;
  minPrice: string;
  maxPrice: string;
  sort: string;
  sale: boolean;
};

const EMPTY_FILTERS: CatalogFilters = {
  query: "",
  category: "",
  brand: "",
  minPrice: "",
  maxPrice: "",
  sort: "newest",
  sale: false,
};

export default function ProductsPage() {
  const { locale, tKey } = useLocale();
  const router = useRouter();
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [brand, setBrand] = useState("");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [sort, setSort] = useState("newest");
  const [sale, setSale] = useState(false);
  const [page, setPage] = useState(1);
  const [busy, setBusy] = useState(false);
  const [initialized, setInitialized] = useState(false);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [activeFilters, setActiveFilters] = useState<CatalogFilters>(EMPTY_FILTERS);
  const [error, setError] = useState("");

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const initialFilters: CatalogFilters = {
      query: params.get("q") || "",
      category: params.get("category") || "",
      brand: params.get("brand") || "",
      minPrice: params.get("min_price") || "",
      maxPrice: params.get("max_price") || "",
      sort: params.get("sort") || "newest",
      sale: params.get("sale") === "1",
    };
    setQuery(initialFilters.query);
    setCategory(initialFilters.category);
    setBrand(initialFilters.brand);
    setMinPrice(initialFilters.minPrice);
    setMaxPrice(initialFilters.maxPrice);
    setSort(initialFilters.sort);
    setSale(initialFilters.sale);
    setActiveFilters(initialFilters);
    setInitialized(true);
  }, []);

  useEffect(() => {
    if (!initialized) return;
    const controller = new AbortController();
    const params = new URLSearchParams({
      q: activeFilters.query,
      category: activeFilters.category,
      brand: activeFilters.brand,
      min_price: activeFilters.minPrice,
      max_price: activeFilters.maxPrice,
      sort: activeFilters.sort,
      sale: activeFilters.sale ? "1" : "0",
      page: String(page),
      lang: locale,
    });

    setBusy(true);
    setError("");
    api<Catalog>(`/public/products?${params.toString()}`, { signal: controller.signal })
      .then((result) => setCatalog(result))
      .catch((cause: unknown) => {
        if (cause instanceof DOMException && cause.name === "AbortError") return;
        setError(tKey("store.products.could_not_load_products_check"));
      })
      .finally(() => {
        if (!controller.signal.aborted) setBusy(false);
      });

    return () => controller.abort();
  }, [initialized, activeFilters, page, locale, tKey]);

  const apply = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setPage(1);
    setFiltersOpen(false);
    setActiveFilters({ query, category, brand, minPrice, maxPrice, sort, sale });
    const params = new URLSearchParams();
    if (query) params.set("q", query);
    if (category) params.set("category", category);
    if (brand) params.set("brand", brand);
    if (minPrice) params.set("min_price", minPrice);
    if (maxPrice) params.set("max_price", maxPrice);
    if (sort !== "newest") params.set("sort", sort);
    if (sale) params.set("sale", "1");
    router.replace(`/products${params.size ? `?${params.toString()}` : ""}`, { scroll: false });
  };

  const reset = () => {
    setQuery("");
    setCategory("");
    setBrand("");
    setMinPrice("");
    setMaxPrice("");
    setSort("newest");
    setSale(false);
    setActiveFilters(EMPTY_FILTERS);
    setPage(1);
    setFiltersOpen(false);
    router.replace("/products", { scroll: false });
  };

  return (
    <section className="section catalog-section">
      <div className="container">
        <div className="page-title-row">
          <div>
            <span className="eyebrow">MICROSTAR / {tKey("store.eyebrow.catalogue")}</span>
            <h1>{tKey("store.products.all_products")}</h1>
            <p>{tKey("store.products.search_compare_and_find_the")}</p>
          </div>
          <div className="catalog-count">{catalog?.total ?? "—"} {tKey("store.product")}</div>
        </div>

        {error && <div className="notice notice-error catalog-error" role="alert">{error}</div>}

        <div className="catalog-layout">
          <aside className={`filter-panel surface ${filtersOpen ? "filters-open" : ""}`}>
            <div className="filter-title">
              <h2><Icon name="filter" /> {tKey("store.products.filter_results")}</h2>
              <div className="filter-title-actions">
                <button className="text-link" onClick={reset} type="button">{tKey("store.products.clear")}</button>
                <button
                  type="button"
                  className="filter-mobile-toggle"
                  onClick={() => setFiltersOpen((open) => !open)}
                  aria-expanded={filtersOpen}
                >
                  {filtersOpen ? tKey("store.products.hide") : tKey("store.products.open_filters")}
                  <Icon name="chevron" size={15} />
                </button>
              </div>
            </div>

            <form className="filter-form" onSubmit={apply}>
              <div className="filter-field">
                <label className="label" htmlFor="catalog-query">{tKey("store.products.search")}</label>
                <input id="catalog-query" className="field" value={query} onChange={(event) => setQuery(event.target.value)} placeholder={tKey("store.products.product_or_brand_name")} />
              </div>
              <div className="filter-field">
                <label className="label" htmlFor="catalog-category">{tKey("store.products.category")}</label>
                <select id="catalog-category" className="field" value={category} onChange={(event) => { setCategory(event.target.value); setPage(1); }}>
                  <option value="">{tKey("store.products.all_categories")}</option>
                  {catalog?.categories.map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}
                </select>
              </div>
              <div className="filter-field">
                <label className="label" htmlFor="catalog-brand">{tKey("store.products.brand")}</label>
                <select id="catalog-brand" className="field" value={brand} onChange={(event) => setBrand(event.target.value)}>
                  <option value="">{tKey("store.products.all_brands")}</option>
                  {catalog?.brands.map((item) => <option key={item} value={item}>{item}</option>)}
                </select>
              </div>
              <div className="price-range">
                <div><label className="label" htmlFor="catalog-min">{tKey("store.products.minimum_price")}</label><input id="catalog-min" className="field" type="number" inputMode="decimal" min="0" value={minPrice} onChange={(event) => setMinPrice(event.target.value)} /></div>
                <div><label className="label" htmlFor="catalog-max">{tKey("store.products.to")}</label><input id="catalog-max" className="field" type="number" inputMode="decimal" min="0" value={maxPrice} onChange={(event) => setMaxPrice(event.target.value)} /></div>
              </div>
              <div className="filter-field">
                <label className="label" htmlFor="catalog-sort">{tKey("store.products.sort_order")}</label>
                <select id="catalog-sort" className="field" value={sort} onChange={(event) => setSort(event.target.value)}>
                  <option value="newest">{tKey("store.products.newest")}</option>
                  <option value="price_asc">{tKey("store.products.price_low_to_high")}</option>
                  <option value="price_desc">{tKey("store.products.price_high_to_low")}</option>
                  <option value="popular">{tKey("store.products.best_sellers")}</option>
                  <option value="name">{tKey("store.products.name")}</option>
                </select>
              </div>
              <label className="check-line"><input type="checkbox" checked={sale} onChange={(event) => setSale(event.target.checked)} />{tKey("store.products.discounted_products_only")}</label>
              <button className="btn btn-teal w-full" type="submit" disabled={busy}>{tKey("store.products.apply_filters")}</button>
            </form>
          </aside>

          <div className="catalog-results" aria-busy={busy}>
            {busy && <div className="loading-line" />}
            {!catalog && busy ? (
              <div className="empty-state"><p>{tKey("store.loading_products")}</p></div>
            ) : catalog ? (
              <>
                <ProductGrid products={catalog.items || []} />
                {catalog.pages > 1 && (
                  <div className="pagination">
                    <button className="btn btn-outline" disabled={page <= 1 || busy} onClick={() => setPage((value) => Math.max(1, value - 1))}>{tKey("store.products.previous")}</button>
                    <span>{page} / {catalog.pages}</span>
                    <button className="btn btn-outline" disabled={page >= catalog.pages || busy} onClick={() => setPage((value) => Math.min(catalog.pages, value + 1))}>{tKey("store.products.next")}</button>
                  </div>
                )}
              </>
            ) : !busy && !error ? <div className="empty-state">{tKey("store.products.no_results_right_now")}</div> : null}
            {error && !catalog && <div className="empty-state"><Link href="/" className="btn btn-outline">{tKey("store.products.back_to_home")}</Link></div>}
          </div>
        </div>
      </div>
    </section>
  );
}
