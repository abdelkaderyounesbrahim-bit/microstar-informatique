"use client";

import Image from "next/image";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Category, Offer, Product } from "@/types";
import { useLocale } from "@/providers/locale-provider";
import { ProductGrid } from "@/components/store/product-grid";
import { SectionHeading } from "@/components/store/section-heading";
import { Icon } from "@/components/ui/icon";
import { STORE_CONTACT_DEFAULTS, formatPhoneDisplay, getInternationalPhone } from "@/lib/store-contact";
import { FlashDealCard } from "@/components/store/flash-deal-card";
import { onCatalogImageError } from "@/lib/image-fallback";

type StoreDetails = {
  name: string;
  phone: string;
  email: string;
  address: string;
  map_url: string;
  facebook_url: string;
  whatsapp_url?: string;
};

const campaignTypeKeys: Record<string, string> = {
  ramadan: "campaigns.types.ramadan",
  back_to_school: "campaigns.types.back_to_school",
  summer: "campaigns.types.summer",
  black_friday: "campaigns.types.black_friday",
  year_end: "campaigns.types.year_end",
  custom: "campaigns.types.custom",
};

type HomeData = {
  campaigns: {
    id: number;
    title: string;
    description: string;
    banner_path: string;
    campaign_type: string;
    product_ids?: number[];
    products?: { id: number; name: string; brand: string; price: string; image: string; slug?: string }[];
    starts_at: string | null;
    ends_at: string | null;
  }[];
  bundles: {
    id: number;
    title: string;
    description: string;
    bundle_price: string;
    image_path?: string;
    products: { id: number; name: string; price: string; image: string }[];
  }[];
  store: StoreDetails;
  categories: (Category & { product_count: number })[];
  featured: Product[];
  popular: Product[];
  offers: Offer[];
  flash_deals: Offer[];
  new_arrivals: Product[];
  most_viewed: Product[];
  recommended: Product[];
};


function ContactCard({
  href,
  title,
  value,
  hint,
  icon,
  variant,
  external = false,
}: {
  href: string;
  title: string;
  value: string;
  hint: string;
  icon: "phone" | "whatsapp" | "mail" | "globe" | "facebook" | "map";
  variant: string;
  external?: boolean;
}) {
  return (
    <a
      className={`contact-method-card ${variant}`}
      href={href}
      target={external ? "_blank" : undefined}
      rel={external ? "noopener noreferrer" : undefined}
    >
      <span className="contact-method-icon"><Icon name={icon} size={21} /></span>
      <span className="contact-method-copy">
        <strong>{title}</strong>
        <b>{value}</b>
        <small>{hint}</small>
      </span>
      <Icon name="arrow" className="contact-method-arrow" size={17} />
    </a>
  );
}

export default function HomePage() {
  const { locale, tKey } = useLocale();
  const [data, setData] = useState<HomeData | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [retry, setRetry] = useState(0);

  const loadHome = useCallback(async (signal: AbortSignal) => {
    setLoading(true);
    setError("");
    try {
      const result = await api<HomeData>(`/public/home?lang=${locale}`, { signal });
      setData(result);
    } catch (cause) {
      if (cause instanceof DOMException && cause.name === "AbortError") return;
      setError(tKey("store.could_not_load_store_data"));
    } finally {
      if (!signal.aborted) setLoading(false);
    }
  }, [locale, tKey]);

  useEffect(() => {
    const controller = new AbortController();
    void loadHome(controller.signal);
    return () => controller.abort();
  }, [loadHome, retry]);

  const store = { ...STORE_CONTACT_DEFAULTS, ...(data?.store || {}) };
  const phoneHref = `tel:${getInternationalPhone(store.phone)}`;
  const whatsappUrl = store.whatsapp_url || STORE_CONTACT_DEFAULTS.whatsapp_url;
  const mapUrl = store.map_url || STORE_CONTACT_DEFAULTS.map_url;

  return (
    <>
      <section className="container hero-wrap">
        <div className="hero">
          <div className="hero-copy">
            <span className="hero-kicker">MICROSTAR INFORMATIQUE · {tKey("store.tiaret")}</span>
            <h1>{tKey("store.everything_for_your_digital_world")}</h1>
            <p>
              {tKey("store.discover_computers_printers_printing_supplies")}
            </p>
            <div className="hero-actions">
              <Link href="/products" className="btn btn-teal">
                {tKey("store.explore_products")} <Icon name="arrow" />
              </Link>
              <a href={whatsappUrl} target="_blank" rel="noopener noreferrer" className="btn hero-whatsapp">
                <Icon name="whatsapp" /> WhatsApp
              </a>
            </div>
          </div>
          <Image src="/logo.svg" alt="" width={430} height={125} className="hero-mark" priority />
        </div>
      </section>

      {error && (
        <div className="container home-error-wrap" role="alert">
          <div className="notice notice-error home-error">
            <span>{error}</span>
            <button type="button" className="btn btn-small btn-outline" onClick={() => setRetry((value) => value + 1)}>
              {tKey("store.try_again")}
            </button>
          </div>
        </div>
      )}

      <section className="section section-categories" id="categories">
        <div className="container">
          <SectionHeading
            title={tKey("store.shop_by_category")}
            subtitle={tKey("store.choose_a_category_to_quickly")}
          />
          {loading && !data ? (
            <div className="category-grid" aria-label={tKey("store.loading_categories")}>
              {Array.from({ length: 5 }).map((_, index) => <div className="category-card category-skeleton" key={index} />)}
            </div>
          ) : (
            <div className="category-grid">
              {data?.categories.map((category, index) => (
                <Link className={`category-card ${category.image_path ? "category-card-with-image" : ""}`} key={category.id} href={`/categories/${category.slug}`}>
                  {category.image_path ? (
                    <img className="category-card-image" src={category.image_path} alt="" loading="lazy" onError={onCatalogImageError} />
                  ) : (
                    <span className={`category-symbol category-symbol-${index % 5}`}>{String(category.name || "M").slice(0, 1).toUpperCase()}</span>
                  )}
                  <span className="category-card-text"><strong>{category.name}</strong><small>{category.product_count} {tKey("store.product")}</small></span>
                </Link>
              ))}
            </div>
          )}
          {data && !data.categories.length && <div className="empty-state">{tKey("store.categories_will_be_available_soon")}</div>}
        </div>
      </section>

      {Boolean(data?.offers.some((offer) => !offer.is_flash_deal)) && (
        <section className="section section-offers" aria-labelledby="home-promotions-title">
          <div className="container">
            <div className="section-head">
              <div>
                <span className="section-kicker section-kicker-offers">{tKey("store.selected_deals")}</span>
                <h2 id="home-promotions-title">{tKey("store.microstar_deals_and_discounts")}</h2>
                <p>{tKey("store.explore_current_discounts_on_selected")}</p>
              </div>
              <Link href="/promotions" className="btn btn-offers-link">
                {tKey("store.view_all_promotions")} <Icon name="arrow" />
              </Link>
            </div>
            <div className="offer-preview-grid">
              {data?.offers.filter((offer) => !offer.is_flash_deal).slice(0, 3).map((offer, index) => (
                <article className={`offer-preview-card offer-preview-${index % 3}`} key={offer.id}>
                  <div className="offer-preview-top">
                    <span className="offer-preview-icon"><Icon name={offer.discount_type === "percent" ? "percent" : "tag"} size={22} /></span>
                    <span className="offer-preview-discount">{offer.discount_type === "percent" ? `-${Number(offer.discount_value).toLocaleString("fr-DZ")}%` : `-${Number(offer.discount_value).toLocaleString("fr-DZ")} دج`}</span>
                  </div>
                  <h3>{offer.title}</h3>
                  <p>{offer.description || tKey("store.a_special_discount_on_selected")}</p>
                  <div className="offer-preview-meta"><span><Icon name="box" size={14} /> {offer.product_count ?? offer.products.length} {tKey("store.product")}</span></div>
                  <Link href={`/promotions/${offer.id}`} className="offer-preview-link">{tKey("store.explore_promotion")} <Icon name="arrow" size={15} /></Link>
                </article>
              ))}
            </div>
          </div>
        </section>
      )}

      {Boolean(data?.flash_deals?.some((offer) => Boolean(offer.ends_at))) && (
        <section className="section section-flash-deals">
          <div className="container">
            <SectionHeading title={tKey("store.flash_deals")} subtitle={tKey("store.limited_time_prices_don_t")} />
            <div className="flash-deal-grid">{(data?.flash_deals ?? []).filter((offer) => Boolean(offer.ends_at)).slice(0, 3).map((offer, index) => <FlashDealCard offer={offer} index={index} key={offer.id} />)}</div>
          </div>
        </section>
      )}

      {Boolean(data?.campaigns?.length) && (
        <section className="section section-campaigns">
          <div className="container">
            <SectionHeading title={tKey("store.microstar_campaigns")} subtitle={tKey("store.seasonal_offers_for_a_limited")} />
            <div className="campaign-grid">
              {data?.campaigns.map((campaign) => (
                <Link href={`/campaigns/${campaign.id}`} className="campaign-card" key={campaign.id}>
                  {campaign.banner_path ? <img src={campaign.banner_path} alt={campaign.title} loading="lazy" onError={onCatalogImageError} /> : <div className="campaign-placeholder"><Icon name="megaphone" size={28} /></div>}
                  <div><span className="campaign-type-chip">{tKey(campaignTypeKeys[campaign.campaign_type] || campaignTypeKeys.custom)}</span><strong dir="rtl" lang="ar">{campaign.title}</strong><p dir="rtl" lang="ar">{campaign.description}</p><span className="campaign-products-count">{campaign.products?.length || 0} {tKey("store.included_product")}</span><span className="feature-card-link">{tKey("store.explore_campaign")} <Icon name="arrow" size={14} /></span></div>
                </Link>
              ))}
            </div>
          </div>
        </section>
      )}

      {Boolean(data?.bundles?.length) && (
        <section className="section section-bundles">
          <div className="container">
            <SectionHeading title={tKey("store.special_bundles")} subtitle={tKey("store.a_selection_of_products_at")} />
            <div className="bundle-grid">
              {data?.bundles.map((bundle) => (
                <article className="bundle-card" key={bundle.id}>
                  {bundle.image_path ? <img className="bundle-card-image" src={bundle.image_path} alt={bundle.title} loading="lazy" onError={onCatalogImageError} /> : <span className="bundle-card-icon"><Icon name="box" size={23} /></span>}
                  <strong dir="rtl" lang="ar">{bundle.title}</strong>
                  <p dir={bundle.description ? "rtl" : "ltr"} lang={bundle.description ? "ar" : locale}>{bundle.description || bundle.products.map((product) => product.name).join(" + ")}</p>
                  <b>{Number(bundle.bundle_price).toLocaleString("fr-DZ")} دج</b>
                  <Link href={`/bundles/${bundle.id}`} className="bundle-view-link">{tKey("store.view_bundle_contents")} <Icon name="arrow" size={14} /></Link>
                  <button type="button" className="btn btn-teal bundle-add-button" onClick={async (event) => {
                    const button = event.currentTarget; button.disabled = true;
                    try { const cart = await api<{ count: number }>("/cart/bundles", { method: "POST", body: JSON.stringify({ bundle_id: bundle.id, quantity: 1 }) }); window.dispatchEvent(new CustomEvent("microstar-cart-updated", { detail: cart.count })); button.textContent = tKey("store.bundle_added"); }
                    catch { button.textContent = tKey("store.could_not_add"); }
                    finally { window.setTimeout(() => { button.disabled = false; button.textContent = tKey("store.add_bundle_to_cart"); }, 1500); }
                  }}>{tKey("store.add_bundle_to_cart")}</button>
                </article>
              ))}
            </div>
          </div>
        </section>
      )}

      {(loading || Boolean(data?.featured?.length)) && (
        <section className="section section-featured">
          <div className="container">
            <SectionHeading
              title={tKey("store.featured_products")}
              subtitle={tKey("store.a_selection_of_products_worth")}
              action={<Link href="/products" className="text-link">{tKey("store.brands.detail.brand_landing_client.all_products")} <Icon name="arrow" size={14} /></Link>}
            />
            <ProductGrid products={data?.featured || []} empty={loading ? tKey("store.loading_products") : undefined} />
          </div>
        </section>
      )}

      {Boolean(data?.new_arrivals?.length) && <section className="section section-new-arrivals"><div className="container"><SectionHeading title={tKey("store.new_arrivals")} subtitle={tKey("store.the_latest_products_added_to")} action={<Link href="/products?sort=newest" className="text-link">{tKey("store.view_all")} <Icon name="arrow" size={14} /></Link>} /><ProductGrid products={data?.new_arrivals ?? []} /></div></section>}

      {Boolean(data?.most_viewed?.length) && <section className="section section-most-viewed"><div className="container"><SectionHeading title={tKey("store.most_viewed")} subtitle={tKey("store.products_getting_the_most_attention")} /><ProductGrid products={data?.most_viewed ?? []} /></div></section>}

      {Boolean(data?.recommended?.length) && <section className="section section-recommended"><div className="container"><SectionHeading title={tKey("store.recommended_for_you")} subtitle={tKey("store.hand_picked_microstar_recommendations")} /><ProductGrid products={data?.recommended ?? []} /></div></section>}

      <section className="section section-popular">
        <div className="container">
          <SectionHeading title={tKey("store.best_sellers")} subtitle={tKey("store.products_included_in_confirmed_microstar")} />
          <ProductGrid products={data?.popular || []} />
        </div>
      </section>

      <section className="section section-contact" id="contact">
        <div className="container">
          <div className="contact-heading">
            <div>
              <span className="contact-eyebrow">{tKey("store.we_are_here_to_help")}</span>
              <h2>{tKey("store.contact_microstar")}</h2>
              <p>{tKey("store.for_questions_about_products_or")}</p>
            </div>
            <span className="contact-location-pill"><Icon name="map" size={15} /> {tKey("store.tiaret_algeria")}</span>
          </div>

          <div className="contact-layout">
            <article className="contact-location-card">
              <div className="contact-location-icon"><Icon name="map" size={25} /></div>
              <span className="contact-location-label">{tKey("store.visit_our_store")}</span>
              <h3>{store.name}</h3>
              <p>{store.address}</p>
              <a href={mapUrl} target="_blank" rel="noopener noreferrer" className="contact-map-button">
                <Icon name="map" size={17} /> {tKey("store.open_the_location_on_the")} <Icon name="arrow" size={15} />
              </a>
              <div className="contact-location-footer">
                <Icon name="clock" size={15} /> {tKey("store.we_are_happy_to_answer")}
              </div>
            </article>

            <div className="contact-methods-grid">
              <ContactCard
                href={phoneHref}
                title={tKey("store.call_us")}
                value={formatPhoneDisplay(store.phone || STORE_CONTACT_DEFAULTS.phone)}
                hint={tKey("store.direct_phone_call")}
                icon="phone"
                variant="contact-phone"
              />
              <ContactCard
                href={whatsappUrl}
                title="WhatsApp"
                value={formatPhoneDisplay(store.phone || STORE_CONTACT_DEFAULTS.phone)}
                hint={tKey("store.message_us_directly_on_whatsapp")}
                icon="whatsapp"
                variant="contact-whatsapp"
                external
              />
              <ContactCard
                href={`mailto:${store.email || STORE_CONTACT_DEFAULTS.email}`}
                title={tKey("store.email")}
                value={store.email || STORE_CONTACT_DEFAULTS.email}
                hint={tKey("store.send_us_a_message")}
                icon="mail"
                variant="contact-email"
              />
              <ContactCard
                href={store.facebook_url || STORE_CONTACT_DEFAULTS.facebook_url}
                title="Facebook"
                value={tKey("store.follow_our_page")}
                hint={tKey("store.news_and_promotions")}
                icon="facebook"
                variant="contact-facebook"
                external
              />
              <ContactCard
                href={mapUrl}
                title={tKey("store.store_address")}
                value={tKey("store.route_de_sougueur_tiaret")}
                hint={tKey("store.get_directions")}
                icon="map"
                variant="contact-map"
                external
              />
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
