"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import type { Category, Offer } from "@/types";
import { api } from "@/lib/api";
import { useLocale } from "@/providers/locale-provider";
import { dzd, shortDate } from "@/lib/format";
import { Icon } from "@/components/ui/icon";
import { FlashDealCard } from "@/components/store/flash-deal-card";

type PromotionsResponse = { offers: Offer[]; flash_deals?: Offer[]; categories?: Category[] };

function discountLabel(offer: Offer) {
  return offer.discount_type === "percent"
    ? `-${Number(offer.discount_value).toLocaleString("fr-DZ")}%`
    : `-${dzd(offer.discount_value)} دج`;
}

function isTimedFlashDeal(offer: Offer) {
  return Boolean(offer.is_flash_deal && offer.ends_at);
}

export default function PromotionsPage() {
  const { locale, tKey } = useLocale();
  const [offers, setOffers] = useState<Offer[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);
  const [query, setQuery] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [kind, setKind] = useState<"all" | "flash" | "standard">("all");
  const [categoryId, setCategoryId] = useState("all");

  const load = useCallback(async (signal: AbortSignal) => {
    setLoading(true);
    setError(false);
    try {
      const result = await api<PromotionsResponse>(`/public/home?lang=${locale}`, { signal });
      setOffers(result.offers || []);
      setCategories(result.categories || []);
    } catch (cause) {
      if (cause instanceof DOMException && cause.name === "AbortError") return;
      setError(true);
    } finally {
      if (!signal.aborted) setLoading(false);
    }
  }, [locale]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load, retry]);

  const filtered = useMemo(() => offers.filter((offer) => {
    if (kind === "flash" && !isTimedFlashDeal(offer)) return false;
    if (kind === "standard" && isTimedFlashDeal(offer)) return false;
    if (categoryId !== "all" && String(offer.category_id ?? "") !== categoryId && !(offer.category_ids || []).some((id) => String(id) === categoryId)) return false;
    const term = query.trim().toLocaleLowerCase();
    if (term && !`${offer.title} ${offer.description} ${offer.category_name}`.toLocaleLowerCase().includes(term)) return false;
    return true;
  }), [offers, kind, categoryId, query]);
  const flashDeals = useMemo(() => filtered.filter(isTimedFlashDeal), [filtered]);
  const standardOffers = useMemo(() => filtered.filter((offer) => !isTimedFlashDeal(offer)), [filtered]);

  return (
    <>
      <section className="promotions-hero">
        <div className="container promotions-hero-inner">
          <div>
            <span className="promotions-eyebrow">MICROSTAR · {tKey("store.eyebrow.special_offers")}</span>
            <h1>{tKey("store.promotions.deals_and_discounts")}</h1>
            <p>{tKey("store.promotions.choose_a_promotion_to_view")}</p>
          </div>
          <div className="promotions-hero-mark"><Icon name="gift" size={54} /></div>
        </div>
      </section>

      <section className="section promotions-page-section">
        <div className="container">
          <div className="promotions-page-head">
            <div>
              <span className="eyebrow">{tKey("store.promotions.microstar_promotions")}</span>
              <h2>{tKey("store.promotions.all_promotions")}</h2>
              <p className="promotions-result-count">{filtered.length} {tKey("store.promotions.matching_promotion")}</p>
            </div>
            <Link href="/products?sale=1" className="btn btn-teal">{tKey("store.promotions.all_discounted_products")} <Icon name="arrow" /></Link>
          </div>

          <div className="promotions-filters" aria-label={tKey("store.promotions.filter_promotions")}>
            <form className="promotions-search-form" role="search" onSubmit={(event) => { event.preventDefault(); setQuery(searchInput.trim()); }}>
              <label className="promotions-search"><Icon name="search" size={18} /><input value={searchInput} onChange={(event) => setSearchInput(event.target.value)} placeholder={tKey("store.promotions.search_for_a_promotion_product")} aria-label={tKey("store.promotions.search_for_a_promotion_product")} /></label>
              <button className="promotions-search-submit" type="submit"><Icon name="search" size={16} /><span>{tKey("store.promotions.search_button")}</span></button>
            </form>
            <select className="field" value={kind} onChange={(event) => setKind(event.target.value as typeof kind)} aria-label={tKey("store.promotions.promotion_type")}>
              <option value="all">{tKey("store.promotions.all_promotion_types")}</option>
              <option value="flash">{tKey("store.promotions.flash_promotions")}</option>
              <option value="standard">{tKey("store.promotions.standard_promotions")}</option>
            </select>
            <select className="field" value={categoryId} onChange={(event) => setCategoryId(event.target.value)} aria-label={tKey("store.promotions.category")}>
              <option value="all">{tKey("store.promotions.all_categories")}</option>
              {categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
            </select>
            {(query || searchInput || kind !== "all" || categoryId !== "all") && <button className="btn btn-outline" type="button" onClick={() => { setQuery(""); setSearchInput(""); setKind("all"); setCategoryId("all"); }}>{tKey("store.promotions.clear_filters")}</button>}
          </div>

          {loading && <div className="promotions-loading"><span />{tKey("store.promotions.loading_promotions")}</div>}
          {error && <div className="notice notice-error promotions-error">{tKey("store.promotions.could_not_load_promotions")} <button className="btn btn-small btn-outline" type="button" onClick={() => setRetry((value) => value + 1)}>{tKey("store.try_again")}</button></div>}

          {!loading && !error && flashDeals.length > 0 && kind !== "standard" && (
            <section className="promotions-flash-section" aria-labelledby="flash-deals-title">
              <div className="section-head"><div><span className="eyebrow">MICROSTAR · {tKey("store.eyebrow.flash_deals")}</span><h2 id="flash-deals-title">{tKey("store.promotions.limited_time_deals")}</h2></div></div>
              <div className="flash-deal-grid promotions-flash-grid">{flashDeals.map((offer, index) => <FlashDealCard offer={offer} index={index} key={offer.id} />)}</div>
            </section>
          )}

          {!loading && !error && filtered.length === 0 && (
            <div className="promotions-empty"><span><Icon name="gift" size={30} /></span><h3>{tKey("store.promotions.no_matching_promotions_found")}</h3><p>{tKey("store.promotions.try_changing_the_filters_or")}</p><button type="button" className="btn btn-outline" onClick={() => { setQuery(""); setSearchInput(""); setKind("all"); setCategoryId("all"); }}>{tKey("store.promotions.view_all_promotions")}</button></div>
          )}

          {!loading && !error && standardOffers.length > 0 && kind !== "flash" && (
            <>
              {kind === "all" && flashDeals.length > 0 && <div className="promotions-standard-heading"><h2>{tKey("store.promotions.more_promotions")}</h2><p>{tKey("store.promotions.standard_discounts_on_products_and")}</p></div>}
              <div className="promotions-all-grid">
              {standardOffers.map((offer, index) => (
                <article className={`promotion-detail-card promotion-detail-${index % 3}`} key={offer.id}>
                  <div className="promotion-detail-top">
                    <span className="promotion-detail-icon"><Icon name={offer.discount_type === "fixed" ? "tag" : "percent"} size={24} /></span>
                    <div className="promotion-detail-discount-wrap">
                      <small>{tKey("store.promotions.special_offer")}</small>
                      <strong className="promotion-detail-value">{discountLabel(offer)}</strong>
                    </div>
                  </div>
                  <div className="promotion-detail-content">
                    <h3>{offer.title}</h3>
                    <p>{offer.description || tKey("store.promotions.enjoy_this_discount_on_the")}</p>
                    <div className="promotion-card-meta">
                      <div className="promotion-period"><Icon name="calendar" size={15} /><span>{offer.starts_at ? shortDate(offer.starts_at) : tKey("store.promotions.detail.from_now")} <b>—</b> {offer.ends_at ? shortDate(offer.ends_at) : tKey("store.promotions.detail.no_end_date")}</span></div>
                      <div className="promotion-product-count"><Icon name="box" size={15} /><span>{offer.product_count ?? offer.products.length} {tKey("store.promotions.included_products")}</span></div>
                    </div>
                    {offer.category_name && <span className="promotion-category-chip">{offer.category_name}</span>}
                    <div className="promotion-product-tags">{(offer.preview_products || offer.products).slice(0, 4).map((product) => <span key={product.id}>{product.name}</span>)}{(offer.product_count ?? offer.products.length) > 4 && <span>+{(offer.product_count ?? offer.products.length) - 4}</span>}</div>
                    <Link href={`/promotions/${offer.id}`} className="promotion-shop-link">{tKey("store.promotions.explore_promotion_and_products")} <Icon name="arrow" size={16} /></Link>
                  </div>
                </article>
              ))}
              </div>
            </>
          )}
        </div>
      </section>
    </>
  );
}
