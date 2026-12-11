"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { api } from "@/lib/api";
import { onCatalogImageError } from "@/lib/image-fallback";
import { useLocale } from "@/providers/locale-provider";
import type { Product } from "@/types";
import { ProductGrid } from "@/components/store/product-grid";
import { Icon } from "@/components/ui/icon";

type Campaign = { id:number; title:string; description:string; banner_path:string; campaign_type:string; starts_at:string|null; ends_at:string|null };
type Response = { campaign: Campaign; products: Product[] };
export default function CampaignDetailPage(){
 const params=useParams<{id:string}>();const {locale,tKey}=useLocale();const [data,setData]=useState<Response|null>(null);const [loading,setLoading]=useState(true);const [error,setError]=useState(false);const [retry,setRetry]=useState(0);
 const load=useCallback(async(signal:AbortSignal)=>{setLoading(true);setError(false);try{setData(await api<Response>(`/public/campaigns/${params.id}?lang=${locale}`,{signal}))}catch(cause){if(cause instanceof DOMException&&cause.name==="AbortError")return;setError(true)}finally{if(!signal.aborted)setLoading(false)}},[params.id,locale]);
 useEffect(()=>{const c=new AbortController();void load(c.signal);return()=>c.abort()},[load,retry]);
 return <><section className="campaign-detail-hero"><div className="container campaign-detail-inner"><div className="campaign-detail-copy"><div className="breadcrumbs"><Link href="/">{tKey("campaigns.detail.home")}</Link><span>/</span><Link href="/campaigns">{tKey("campaigns.detail.campaigns")}</Link></div><span className="eyebrow">MICROSTAR · {tKey("campaigns.detail.campaign")}</span><h1 dir="rtl" lang="ar">{data?.campaign.title||tKey("campaigns.detail.campaign_details")}</h1><p dir="rtl" lang="ar">{data?.campaign.description}</p><span className="campaign-detail-count"><Icon name="box"/>{data?.products.length||0} {tKey("campaigns.detail.included_product")}</span></div>{data?.campaign.banner_path&&<div className="campaign-detail-banner-frame"><img src={data.campaign.banner_path} alt={data.campaign.title} onError={onCatalogImageError}/></div>}</div></section><section className="section"><div className="container"><SectionProducts products={data?.products||[]} loading={loading} error={error} retry={()=>setRetry(v=>v+1)} /></div></section></>;
}
function SectionProducts({products,loading,error,retry}:{products:Product[];loading:boolean;error:boolean;retry:()=>void}){const {tKey}=useLocale();return <><div className="section-head"><div><h2>{tKey("campaigns.detail.campaign_products")}</h2><p>{tKey("campaigns.detail.browse_the_products_selected_for_this_campaign")}</p></div></div>{loading?<div className="empty-state">{tKey("campaigns.detail.loading")}</div>:error?<div className="notice notice-error">{tKey("campaigns.detail.could_not_load_the_campaign")} <button className="btn btn-small" onClick={retry}>{tKey("campaigns.detail.try_again")}</button></div>:<ProductGrid products={products} empty={tKey("campaigns.detail.no_products_have_been_added_to_this_campaign_yet")}/>}</>}
