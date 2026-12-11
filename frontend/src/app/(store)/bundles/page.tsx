"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { onCatalogImageError } from "@/lib/image-fallback";
import { useLocale } from "@/providers/locale-provider";
import { dzd } from "@/lib/format";
import { Icon } from "@/components/ui/icon";

type Bundle = {id:number;title:string;description:string;bundle_price:string;image_path:string;products:{id:number;name:string;image_url?:string;price:string}[]};
export default function BundlesPage(){const {locale,tKey}=useLocale();const [items,setItems]=useState<Bundle[]>([]);const [loading,setLoading]=useState(true);useEffect(()=>{let active=true;api<{items:Bundle[]}>(`/public/bundles?lang=${locale}`).then(r=>{if(active)setItems(r.items||[])}).catch(()=>{if(active)setItems([])}).finally(()=>{if(active)setLoading(false)});return()=>{active=false}},[locale]);return <><section className="feature-list-hero feature-bundle-hero"><div className="container"><span className="promotions-eyebrow">MICROSTAR · {tKey("bundles.list.eyebrow")}</span><h1>{tKey("bundles.list.title")}</h1><p>{tKey("bundles.list.intro")}</p></div></section><section className="section"><div className="container"><div className="feature-list-grid">{loading&&<div className="empty-state">{tKey("bundles.list.loading_bundles")}</div>}{!loading&&items.map(bundle=><article className="bundle-card feature-list-card" key={bundle.id}>{bundle.image_path?<img className="bundle-card-image" src={bundle.image_path} alt={bundle.title} loading="lazy" onError={onCatalogImageError}/>:<span className="bundle-card-icon"><Icon name="box" size={26}/></span>}<strong dir="rtl" lang="ar">{bundle.title}</strong><p dir="rtl" lang="ar">{bundle.description}</p><b>{dzd(bundle.bundle_price)} دج</b><small>{bundle.products.length} {tKey("bundles.list.products_in_this_bundle")}</small><Link className="bundle-view-link" href={`/bundles/${bundle.id}`}>{tKey("bundles.list.view_bundle_contents")} <Icon name="arrow" size={14}/></Link></article>)}{!loading&&items.length===0&&<div className="empty-state">{tKey("bundles.list.no_bundles_are_available_at_the_moment")}</div>}</div></div></section></>}
