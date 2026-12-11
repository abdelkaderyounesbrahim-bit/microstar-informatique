"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { onCatalogImageError } from "@/lib/image-fallback";
import { useLocale } from "@/providers/locale-provider";
import { Icon } from "@/components/ui/icon";

type Campaign = { id: number; title: string; description: string; banner_path: string; campaign_type: string; products: {id:number;name:string}[]; starts_at: string|null; ends_at:string|null };
export default function CampaignsPage() {
  const { locale, tKey } = useLocale();
  const [items, setItems] = useState<Campaign[]>([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => { let active=true; api<Campaign[]>(`/public/campaigns?lang=${locale}`).then(rows=>{if(active)setItems(rows)}).catch(()=>{if(active)setItems([])}).finally(()=>{if(active)setLoading(false)}); return()=>{active=false}; },[locale]);
  const campaignTypeKeys: Record<string, string> = {
    "ramadan": "campaigns.types.ramadan",
    "back_to_school": "campaigns.types.back_to_school",
    "summer": "campaigns.types.summer",
    "black_friday": "campaigns.types.black_friday",
    "year_end": "campaigns.types.year_end",
    "custom": "campaigns.types.custom"
};
  const campaignTypeLabel = (type: string) => tKey(campaignTypeKeys[type] || campaignTypeKeys.custom);
  return <><section className="feature-list-hero feature-campaign-hero"><div className="container"><span className="promotions-eyebrow">MICROSTAR · {tKey("campaigns.list.seasonal_campaigns")}</span><h1>{tKey("campaigns.list.microstar_campaigns")}</h1><p>{tKey("campaigns.list.intro")}</p></div></section>
    <section className="section"><div className="container"><div className="feature-list-grid">{loading&&<div className="empty-state">{tKey("campaigns.list.loading_campaigns")}</div>}{!loading&&items.map(item=><Link href={`/campaigns/${item.id}`} className="campaign-card feature-list-card" key={item.id}>{item.banner_path?<img src={item.banner_path} alt={item.title} loading="lazy" onError={onCatalogImageError}/>:<span className="feature-list-placeholder"><Icon name="megaphone" size={30}/></span>}<div><span className="campaign-type-chip">{campaignTypeLabel(item.campaign_type)}</span><strong dir="rtl" lang="ar">{item.title}</strong><p dir="rtl" lang="ar">{item.description}</p><small>{item.products?.length||0} {(item.products?.length || 0) === 1 ? tKey("campaigns.list.included_product") : tKey("campaigns.list.included_products")}</small><span className="feature-card-link">{tKey("campaigns.list.explore_campaign") } <Icon name="arrow" size={14}/></span></div></Link>)}{!loading&&items.length===0&&<div className="empty-state">{tKey("campaigns.list.no_campaigns_are_available_at_the_moment")}</div>}</div></div></section></>;
}
