"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { api } from "@/lib/api";
import type { Offer, Product } from "@/types";
import { useLocale } from "@/providers/locale-provider";
import { ProductGrid } from "@/components/store/product-grid";
import { Icon } from "@/components/ui/icon";
import { dzd } from "@/lib/format";

type Response = { offer: Offer; products: Product[] };

function parseOfferDate(value: string) {
  const normalized = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value) ? value : `${value}Z`;
  return new Date(normalized);
}

function offerDate(value: string | null, locale: "ar" | "fr" | "en", fallback: string) {
  if (!value) return fallback;
  const date = parseOfferDate(value);
  if (Number.isNaN(date.getTime())) return fallback;
  const language = locale === "ar" ? "ar-DZ" : locale === "fr" ? "fr-FR" : "en-GB";
  return new Intl.DateTimeFormat(language, { day: "2-digit", month: "short", year: "numeric" }).format(date);
}

type Countdown = { expired: boolean; days: number; hours: number; minutes: number; seconds: number };

function remainingTime(value: string | null): Countdown | null {
  if (!value) return null;
  const normalized = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value) ? value : `${value}Z`;
  const milliseconds = new Date(normalized).getTime() - Date.now();
  if (!Number.isFinite(milliseconds) || milliseconds <= 0) return { expired: true, days: 0, hours: 0, minutes: 0, seconds: 0 };
  return {
    expired: false,
    days: Math.floor(milliseconds / 86_400_000),
    hours: Math.floor((milliseconds / 3_600_000) % 24),
    minutes: Math.floor((milliseconds / 60_000) % 60),
    seconds: Math.floor((milliseconds / 1_000) % 60),
  };
}

export default function PromotionDetailPage() {
  const params = useParams<{ id: string }>();
  const { locale, tKey } = useLocale();
  const [data, setData] = useState<Response | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);
  const [countdown, setCountdown] = useState<Countdown | null>(null);
  const load = useCallback(async (signal: AbortSignal) => {
    setLoading(true);
    setError(false);
    try {
      setData(await api<Response>(`/public/offers/${params.id}?lang=${locale}`, { signal }));
    } catch (cause) {
      if (cause instanceof DOMException && cause.name === "AbortError") return;
      setError(true);
    } finally {
      if (!signal.aborted) setLoading(false);
    }
  }, [params.id, locale]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load, retry]);

  const offer = data?.offer;
  const flashDeal = Boolean(offer?.is_flash_deal);
  useEffect(() => {
    if (!flashDeal || !offer?.ends_at) {
      setCountdown(null);
      return;
    }
    const update = () => setCountdown(remainingTime(offer.ends_at));
    update();
    const timer = window.setInterval(update, 1000);
    return () => window.clearInterval(timer);
  }, [flashDeal, offer?.ends_at]);

  const offerTitleKey = (offer?.title || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase();
  const themeClass = offerTitleKey.includes("imprimante")
    ? "is-imprimantes"
    : offerTitleKey.includes("espace de travail")
      ? "is-workspace"
      : "";
  const discount = offer
    ? offer.discount_type === "percent"
      ? `-${Number(offer.discount_value).toLocaleString(locale === "ar" ? "ar-DZ" : locale === "fr" ? "fr-DZ" : "en-GB")}%`
      : `-${dzd(offer.discount_value)} DZD`
    : "";
  const startDate = offerDate(offer?.starts_at || null, locale, tKey("store.promotions.detail.from_now"));
  const endDate = offerDate(offer?.ends_at || null, locale, tKey("store.promotions.detail.no_end_date"));

  return <>
    <section className={`promotion-detail-hero ${flashDeal ? "is-flash" : "is-standard"} ${themeClass}`}>
      <div className="container promotion-detail-hero-inner">
        <div className="breadcrumbs promotion-detail-breadcrumbs">
          <Link href="/">{tKey("store.blog.detail.blog_article_client.home")}</Link><span>/</span>
          <Link href="/promotions">{tKey("store.promotions.detail.promotions")}</Link><span>/</span>
          <span>{offer?.title || "MICROSTAR"}</span>
        </div>

        {offer ? (
          <article className="promotion-detail-showcase">
            <div className="promotion-detail-copy">
              <div className="promotion-detail-badges">
                <span className="promotion-kind-chip"><Icon name={flashDeal ? "zap" : "tag"} size={14} />{flashDeal ? tKey("store.promotions.detail.limited_time_offer") : tKey("store.promotions.detail.special_offer")}</span>
                {flashDeal && <span className="promotion-flash-chip">{tKey("store.promotions.flash_deal")}</span>}
              </div>
              <span className="promotion-detail-overline">MICROSTAR · {tKey("store.promotions.deals_and_discounts")}</span>
              <h1>{offer.title}</h1>
              <p>{offer.description || tKey("store.promotions.choose_a_promotion_to_view")}</p>
              <div className="promotion-detail-benefit">
                <span className="promotion-detail-benefit-icon"><Icon name="gift" size={22} /></span>
                <span><small>{tKey("store.promotions.special_offer")}</small><strong>{discount}</strong></span>
              </div>
            </div>

            <div className="promotion-detail-side">
              <div className="promotion-detail-date-card">
                <div className="promotion-date-card-head">
                  <span className="promotion-date-icon"><Icon name="calendar" size={20} /></span>
                  <span><small>{tKey("store.promotions.offer_period")}</small><strong>{flashDeal ? tKey("store.promotions.flash_deal") : tKey("store.promotions.special_offer")}</strong></span>
                </div>
                <div className="promotion-date-range">
                  <div><small>{tKey("store.promotions.detail.from_now")}</small><strong>{startDate}</strong></div>
                  <span className="promotion-date-arrow"><Icon name="arrow" size={18} /></span>
                  <div><small>{tKey("store.promotions.ends_on")}</small><strong>{endDate}</strong></div>
                </div>
                {flashDeal && <div className={`promotion-detail-countdown ${countdown?.expired ? "is-ended" : ""}`} aria-live="off">
                  <div className="promotion-countdown-heading"><Icon name="clock" size={16} /><span>{tKey("store.components.flash_deal_card.limited_time")}</span></div>
                  {countdown?.expired ? <strong className="promotion-countdown-ended">{tKey("store.components.flash_deal_card.deal_ended")}</strong> : countdown ? <div className="promotion-countdown-parts">
                    {countdown.days > 0 && <span><b>{countdown.days}</b><small>{tKey("store.components.flash_deal_card.d")}</small></span>}
                    <span><b>{String(countdown.hours).padStart(2, "0")}</b><small>{tKey("store.components.flash_deal_card.h")}</small></span>
                    <span><b>{String(countdown.minutes).padStart(2, "0")}</b><small>{tKey("store.components.flash_deal_card.m")}</small></span>
                    <span><b>{String(countdown.seconds).padStart(2, "0")}</b><small>{tKey("store.components.flash_deal_card.s")}</small></span>
                  </div> : <strong className="promotion-countdown-ended">{tKey("store.components.flash_deal_card.limited_time")}</strong>}
                </div>}
              </div>
              <div className="promotion-detail-side-note"><Icon name="package" size={18} /><span>{offer.product_count ?? data?.products.length ?? 0} {tKey("store.promotions.included_products")}</span></div>
              <Link href="#promotion-products" className="promotion-detail-primary-link">{tKey("store.promotions.explore_promotion_and_products")} <Icon name="arrow" size={16} /></Link>
            </div>
          </article>
        ) : (
          <div className="promotion-detail-loading-card">
            <span className="promotion-kind-chip">{tKey("store.promotions.detail.limited_time_offer")}</span>
            <h1>{tKey("store.promotions.detail.promotion_details")}</h1>
            <p>{loading ? tKey("store.promotions.detail.loading_promotion") : tKey("store.promotions.detail.could_not_load_promotion_details")}</p>
          </div>
        )}
      </div>
    </section>

    <section className="section promotion-products-section" id="promotion-products">
      <div className="container">
        <div className="section-head promotion-products-heading">
          <div><span className="eyebrow">MICROSTAR · {tKey("store.promotions.detail.promotions")}</span><h2>{tKey("store.promotions.detail.products_included_in_this_promotion")}</h2><p>{tKey("store.promotions.detail.displayed_prices_include_the_discount")}</p></div>
          <Link href="/promotions" className="btn btn-outline"><Icon name="arrow" size={15} />{tKey("store.promotions.detail.all_promotions")}</Link>
        </div>
        {loading && <div className="empty-state">{tKey("store.promotions.detail.loading_promotion")}</div>}
        {error && <div className="notice notice-error">{tKey("store.promotions.detail.could_not_load_promotion_details")} <button className="btn btn-small btn-outline" onClick={() => setRetry((value) => value + 1)}>{tKey("store.try_again")}</button></div>}
        {!loading && !error && <ProductGrid products={data?.products || []} empty={tKey("store.promotions.detail.no_products_are_currently_available")} />}
      </div>
    </section>
  </>;
}
