"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Icon } from "@/components/ui/icon";
import { useLocale } from "@/providers/locale-provider";
import type { Offer } from "@/types";

function remaining(end: string | null) {
  if (!end) return null;
  const normalized = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(end) ? end : `${end}Z`;
  const ms = new Date(normalized).getTime() - Date.now();
  if (ms <= 0) return { expired: true, days: 0, hours: 0, minutes: 0, seconds: 0 };
  return { expired: false, days: Math.floor(ms / 86400000), hours: Math.floor((ms / 3600000) % 24), minutes: Math.floor((ms / 60000) % 60), seconds: Math.floor((ms / 1000) % 60) };
}

export function FlashDealCard({ offer, index = 0 }: { offer: Offer; index?: number }) {
  const { tKey } = useLocale();
  const [time, setTime] = useState<ReturnType<typeof remaining>>(null);
  useEffect(() => {
    setTime(remaining(offer.ends_at));
    const timer = window.setInterval(() => setTime(remaining(offer.ends_at)), 1000);
    return () => window.clearInterval(timer);
  }, [offer.ends_at]);
  return (
    <article className={`flash-deal-card flash-deal-tone-${index % 3}`}>
      <div className="flash-deal-top"><span><Icon name={offer.discount_type === "percent" ? "zap" : "tag"} /> {tKey("store.components.flash_deal_card.limited_deal")}</span><b>{offer.discount_type === "percent" ? `-${Number(offer.discount_value).toLocaleString("fr-DZ")}%` : `-${Number(offer.discount_value).toLocaleString("fr-DZ")} دج`}</b></div>
      <h3>{offer.title}</h3>
      <p>{offer.description || tKey("store.components.flash_deal_card.get_this_deal_before_it")}</p>
      <div className="flash-deal-countdown" aria-live="off">
        {time?.expired ? <strong>{tKey("store.components.flash_deal_card.deal_ended")}</strong> : time ? <>
          {time.days > 0 && <span><b>{time.days}</b><small>{tKey("store.components.flash_deal_card.d")}</small></span>}
          <span><b>{String(time.hours).padStart(2, "0")}</b><small>{tKey("store.components.flash_deal_card.h")}</small></span>
          <span><b>{String(time.minutes).padStart(2, "0")}</b><small>{tKey("store.components.flash_deal_card.m")}</small></span>
          <span><b>{String(time.seconds).padStart(2, "0")}</b><small>{tKey("store.components.flash_deal_card.s")}</small></span>
        </> : <strong>{tKey("store.components.flash_deal_card.limited_time")}</strong>}
      </div>
      <Link href={`/promotions/${offer.id}`} className="flash-deal-link">{tKey("store.components.flash_deal_card.view_deal")} <Icon name="arrow" size={15} /></Link>
    </article>
  );
}
