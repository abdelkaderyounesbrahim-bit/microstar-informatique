"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Order } from "@/types";
import { useLocale } from "@/providers/locale-provider";
import { dzd } from "@/lib/format";

export default function OrderConfirmationPage() { const { reference } = useParams<{ reference: string ;}>(); const { tKey } = useLocale(); const [order, setOrder] = useState<Order | null>(null); useEffect(() => { api<Order>(`/orders/${encodeURIComponent(reference)}`).then(setOrder).catch(() => setOrder(null)) ;}, [reference]); return <section className="section"><div className="container narrow-container"><div className="surface confirmation-card"><div className="confirmation-mark">✓</div><h1>{tKey("store.order.detail.your_order_has_been_received")}</h1><p>{tKey("store.order.detail.the_microstar_team_will_call")}</p><div className="reference-box"><small>{tKey("store.order.detail.order_number")}</small><strong>{reference}</strong></div>{order && <><div className="summary-row total"><span>{tKey("store.cart.products_total")}</span><strong>{dzd(order.total)} دج</strong></div>{order.items?.map(item => <div className="summary-row" key={item.id}><span>{item.product_name} × {item.quantity}</span><strong>{dzd(item.line_total)} دج</strong></div>)}</>}<div className="delivery-note prominent">{tKey("store.order.detail.the_amount_excludes_delivery_fees")}</div><Link href="/" className="btn btn-teal">{tKey("store.order.detail.back_to_store")}</Link></div></div></section> ;}
