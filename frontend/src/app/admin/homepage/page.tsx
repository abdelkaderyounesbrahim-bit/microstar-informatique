"use client";

import { useEffect, useState } from "react";
import { AdminPageTitle, AdminPanel, ErrorState } from "@/components/admin/admin-primitives";
import { Icon } from "@/components/ui/icon";
import { api } from "@/lib/api";
import { dzd } from "@/lib/format";
import { useLocale } from "@/providers/locale-provider";

type ProductChoice = {
  id: number;
  name: string;
  name_ar?: string;
  name_latin?: string;
  brand: string;
  sku: string;
  price: string;
  image_url: string;
};
type HomeSettings = {
  featured_product_ids: number[];
  featured_products: ProductChoice[];
  featured_mode: "auto" | "manual";
  recommended_mode: "auto" | "manual";
  recommended_product_ids: number[];
  recommended_products: ProductChoice[];
};

function ProductList({
  title,
  products,
  onMove,
  onRemove,
  tKey,
  locale,
}: {
  title: string;
  products: ProductChoice[];
  onMove: (index: number, direction: -1 | 1) => void;
  onRemove: (id: number) => void;
  tKey: (key: string) => string;
  locale: "ar" | "fr" | "en";
}) {
  return (
    <AdminPanel title={`${title} (${products.length})`}>
      {products.length ? <div className="homepage-curated-list">
        {products.map((product, index) => <div className="homepage-curated-item" key={product.id}>
          <span className="homepage-curated-order">{index + 1}</span>
          <img src={product.image_url || "/product-placeholder.svg"} alt={product.name} loading="lazy" />
          <span className="homepage-curated-copy"><strong>{locale === "ar" ? product.name_ar || product.name : product.name_latin || product.name}</strong><small>{product.brand || product.sku} · {dzd(product.price)} دج</small></span>
          <div className="homepage-curated-actions">
            <button type="button" className="btn btn-small btn-outline" onClick={() => onMove(index, -1)} disabled={index === 0} aria-label={tKey("admin.homepage.move_up")}>↑</button>
            <button type="button" className="btn btn-small btn-outline" onClick={() => onMove(index, 1)} disabled={index === products.length - 1} aria-label={tKey("admin.homepage.move_down")}>↓</button>
            <button type="button" className="btn btn-small btn-danger" onClick={() => onRemove(product.id)} aria-label={tKey("admin.homepage.remove")}><Icon name="close" size={14} /></button>
          </div>
        </div>)}
      </div> : <div className="admin-empty">{tKey("admin.homepage.you_have_not_selected_any")}</div>}
    </AdminPanel>
  );
}

export default function HomePageControl() {
  const { locale, tKey } = useLocale();
  const [featured, setFeatured] = useState<ProductChoice[]>([]);
  const [featuredMode, setFeaturedMode] = useState<"auto" | "manual">("auto");
  const [recommended, setRecommended] = useState<ProductChoice[]>([]);
  const [recommendedMode, setRecommendedMode] = useState<"auto" | "manual">("auto");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<ProductChoice[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    api<HomeSettings>("/admin/home-settings", { signal: controller.signal })
      .then((data) => {
        setFeatured(data.featured_products || []);
        setFeaturedMode(data.featured_mode || "auto");
        setRecommended(data.recommended_products || []);
        setRecommendedMode(data.recommended_mode || "auto");
      })
      .catch(() => { if (!controller.signal.aborted) setError(tKey("admin.homepage.could_not_load_homepage_settings")); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [refresh, tKey]);

  useEffect(() => {
    const term = query.trim();
    if (term.length < 2) { setResults([]); return; }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      api<{ items: ProductChoice[] }>(`/admin/products/search?q=${encodeURIComponent(term)}`, { signal: controller.signal })
        .then((data) => setResults(data.items || []))
        .catch(() => { if (!controller.signal.aborted) setResults([]); });
    }, 220);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [query]);

  function addTo(list: "featured" | "recommended", item: ProductChoice) {
    if (list === "featured") setFeatured((current) => current.some((row) => row.id === item.id) ? current : [...current, item]);
    else setRecommended((current) => current.some((row) => row.id === item.id) ? current : [...current, item]);
  }
  function move(list: "featured" | "recommended", index: number, direction: -1 | 1) {
    const setter = list === "featured" ? setFeatured : setRecommended;
    setter((current) => {
      const next = [...current];
      const target = index + direction;
      if (target < 0 || target >= next.length) return current;
      [next[index], next[target]] = [next[target], next[index]];
      return next;
    });
  }
  function remove(list: "featured" | "recommended", id: number) {
    const setter = list === "featured" ? setFeatured : setRecommended;
    setter((current) => current.filter((item) => item.id !== id));
  }

  async function save() {
    setSaving(true); setError(""); setNotice("");
    try {
      const saved = await api<HomeSettings & { ok: boolean }>("/admin/home-settings", {
        method: "PUT",
        body: JSON.stringify({
          featured_product_ids: featured.map((item) => item.id),
          featured_mode: featuredMode,
          recommended_mode: recommendedMode,
          recommended_product_ids: recommended.map((item) => item.id),
        }),
      });
      setNotice(tKey("admin.homepage.homepage_layout_saved"));
    } catch {
      setError(tKey("admin.homepage.could_not_save_settings_make"));
    } finally { setSaving(false); }
  }

  if (loading) return <div className="admin-empty">{tKey("admin.homepage.loading_homepage_settings")}</div>;

  return <>
    <AdminPageTitle title={tKey("admin.homepage.homepage_controls")} subtitle={tKey("admin.homepage.choose_and_arrange_the_products")} action={<button type="button" className="btn btn-teal" onClick={save} disabled={saving}><Icon name="check" size={16}/>{saving ? tKey("admin.blog.saving") : tKey("admin.homepage.save_changes")}</button>} />
    {error && <ErrorState message={error} />}
    {notice && <div className="notice category-notice">{notice}</div>}

    <AdminPanel title={tKey("admin.homepage.add_products_to_sections")}>
      <label className="label" htmlFor="homepage-product-search">{tKey("admin.homepage.search_for_a_product_by")}</label>
      <input id="homepage-product-search" className="field" value={query} onChange={(event) => setQuery(event.target.value)} placeholder={tKey("admin.homepage.example_asus_vivobook_or_hp")} />
      {results.length > 0 && <div className="homepage-search-results">
        {results.map((item) => <div className="homepage-search-result" key={item.id}>
          <img src={item.image_url || "/product-placeholder.svg"} alt={item.name} loading="lazy" />
          <span><strong>{locale === "ar" ? item.name_ar || item.name : item.name_latin || item.name}</strong><small>{item.brand} · {dzd(item.price)} دج</small></span>
          <div><button type="button" className="btn btn-small btn-outline" onClick={() => addTo("featured", item)} disabled={featured.some((row) => row.id === item.id)}>{tKey("admin.homepage.featured")}</button><button type="button" className="btn btn-small btn-outline" onClick={() => addTo("recommended", item)} disabled={recommended.some((row) => row.id === item.id)}>{tKey("admin.homepage.recommended")}</button></div>
        </div>)}
      </div>}
      {query.trim().length >= 2 && results.length === 0 && <small className="admin-hint">{tKey("admin.homepage.no_matching_results")}</small>}
    </AdminPanel>

    <div className="admin-two-column homepage-curation-columns">
      <AdminPanel title={tKey("admin.homepage.featured_products")}>
        <label className="label" htmlFor="featured-mode">{tKey("admin.homepage.featured_selection_method")}</label>
        <select id="featured-mode" className="field" value={featuredMode} onChange={(event) => setFeaturedMode(event.target.value as "auto" | "manual")}>
          <option value="auto">{tKey("admin.homepage.automatic_featured_selection")}</option>
          <option value="manual">{tKey("admin.homepage.manual_featured_selection")}</option>
        </select>
        {featuredMode === "auto" ? (
          <div className="homepage-auto-note"><Icon name="zap" size={18}/><span>{tKey("admin.homepage.featured_automatic_help")}</span></div>
        ) : (
          <ProductList title={tKey("admin.homepage.selected_featured_products")} products={featured} onMove={(index, direction) => move("featured", index, direction)} onRemove={(id) => remove("featured", id)} tKey={tKey} locale={locale} />
        )}
      </AdminPanel>
      <AdminPanel title={tKey("admin.homepage.recommended_section")}>
        <label className="label" htmlFor="recommended-mode">{tKey("admin.homepage.product_selection_method")}</label>
        <select id="recommended-mode" className="field" value={recommendedMode} onChange={(event) => setRecommendedMode(event.target.value as "auto" | "manual")}>
          <option value="auto">{tKey("admin.homepage.automatic_based_on_confirmed_orders")}</option>
          <option value="manual">{tKey("admin.homepage.manual_i_choose_the_products")}</option>
        </select>
        {recommendedMode === "auto" ? <div className="homepage-auto-note"><Icon name="zap" size={18}/><span>{tKey("admin.homepage.the_store_automatically_selects_suitable")}</span></div> : <ProductList title={tKey("admin.homepage.manually_recommended_products")} products={recommended} onMove={(index, direction) => move("recommended", index, direction)} onRemove={(id) => remove("recommended", id)} tKey={tKey} locale={locale} />}
      </AdminPanel>
    </div>
    <div className="admin-form-actions"><button type="button" className="btn btn-teal" onClick={save} disabled={saving}><Icon name="check" size={16}/>{saving ? tKey("admin.blog.saving") : tKey("admin.homepage.save_homepage_settings")}</button></div>
    <p className="admin-hint">{tKey("admin.homepage.switching_to_automatic_mode_does")}</p>
  </>;
}
