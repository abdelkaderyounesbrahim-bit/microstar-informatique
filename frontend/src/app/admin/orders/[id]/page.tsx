"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api, downloadPdf } from "@/lib/api";
import type { Order } from "@/types";
import { useLocale } from "@/providers/locale-provider";
import { dzd, shortDate } from "@/lib/format";
import { AdminPanel, LoadingState } from "@/components/admin/admin-primitives";
import { Button } from "@/components/ui/button";

export default function OrderDetailAdmin() {
  const { id } = useParams<{ id: string }>();
  const { tKey } = useLocale();
  const [order, setOrder] = useState<Order | null>(null);
  const [busy, setBusy] = useState(false);
  const [noteBusy, setNoteBusy] = useState(false);
  const [internalNote, setInternalNote] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    api<Order>(`/admin/orders/${id}`, { signal: controller.signal }).then((data) => { setOrder(data); setInternalNote(data.internal_note || ""); }).catch(() => { if (!controller.signal.aborted) setError(tKey("admin.orders.detail.could_not_load_the_order")); });
    return () => controller.abort();
  }, [id, tKey]);

  if (!order) return <LoadingState />;
  const status = async (next: "confirmed" | "cancelled") => {
    setBusy(true); setError("");
    try { await api(`/admin/orders/${id}/status`, { method: "PATCH", body: JSON.stringify({ status: next }) }); setOrder({ ...order, status: next }); }
    catch { setError(tKey("admin.orders.detail.could_not_update_the_order")); }
    finally { setBusy(false); }
  };
  const saveNote = async () => {
    setNoteBusy(true); setError(""); setNotice("");
    try { await api(`/admin/orders/${id}/internal-note`, { method: "PATCH", body: JSON.stringify({ internal_note: internalNote }) }); setOrder({ ...order, internal_note: internalNote }); setNotice(tKey("admin.orders.detail.internal_note_saved")); }
    catch { setError(tKey("admin.orders.detail.could_not_save_the_note")); }
    finally { setNoteBusy(false); }
  };
  const pdf = () => downloadPdf(`/admin/orders/${id}/pdf`, `MICROSTAR-${order.reference}.pdf`).catch(() => setError(tKey("admin.orders.detail.could_not_generate_the_pdf")));
  return <>
    <div className="admin-page-title"><div><Link href="/admin/orders" className="text-link">← {tKey("admin.orders.detail.back_to_orders")}</Link><h2>{order.reference}</h2><p>{shortDate(order.created_at)}</p></div><Button variant="outline" onClick={pdf}>PDF ↓</Button></div>
    {error && <div className="notice notice-error">{error}</div>}{notice && <div className="notice category-notice">{notice}</div>}
    <div className="admin-two-column order-detail-grid">
      <AdminPanel title={tKey("admin.orders.detail.customer_details")}><div className="detail-pairs"><div><small>{tKey("store.products.name")}</small><strong>{order.first_name} {order.last_name}</strong></div><div><small>{tKey("admin.orders.detail.phone")}</small><strong><a href={`tel:${order.phone}`}>{order.phone}</a></strong></div><div><small>{tKey("store.checkout.province")}</small><strong>{order.wilaya}</strong></div><div><small>{tKey("store.checkout.municipality")}</small><strong>{order.municipality}</strong></div><div className="full"><small>{tKey("admin.orders.detail.address")}</small><strong>{order.address || "—"}</strong></div><div className="full"><small>{tKey("admin.orders.detail.customer_note")}</small><strong>{order.customer_note || "—"}</strong></div></div></AdminPanel>
      <AdminPanel title={tKey("admin.orders.detail.order_status")}><span className={`status-badge ${order.status}`}>{order.status === "confirmed" ? tKey("admin.orders.confirmed") : order.status === "cancelled" ? tKey("admin.orders.cancelled") : tKey("admin.orders.pending")}</span><p className="admin-hint">{tKey("admin.orders.detail.contact_the_customer_to_confirm")}</p><div className="flex gap-2 flex-wrap"><Button variant="teal" disabled={busy || order.status === "confirmed"} onClick={() => status("confirmed")}>{tKey("admin.orders.confirm_order")}</Button><Button variant="outline" disabled={busy || order.status === "cancelled"} onClick={() => status("cancelled")}>{tKey("admin.orders.cancel_order")}</Button></div></AdminPanel>
    </div>
    <AdminPanel title={tKey("admin.orders.detail.internal_admin_note")}><p className="admin-hint">{tKey("admin.orders.detail.this_note_is_not_visible")}</p><textarea className="field" rows={4} maxLength={3000} value={internalNote} onChange={(event) => setInternalNote(event.target.value)} placeholder={tKey("admin.orders.detail.example_customer_contacted_requested_a")} /><div className="admin-form-actions"><Button variant="teal" disabled={noteBusy} onClick={saveNote}>{noteBusy ? tKey("admin.blog.saving") : tKey("admin.orders.detail.save_note")}</Button></div></AdminPanel>
    <AdminPanel title={tKey("admin.orders.detail.ordered_products")}><div className="order-product-list">{order.items?.map(item => <div className="order-product-row" key={item.id}><div className="order-product-main"><img className="order-product-thumbnail" src={item.image_url || "/product-placeholder.svg"} alt={item.product_name} loading="lazy"/><span><strong>{item.product_name}</strong><small>{item.sku || "—"} · {tKey("admin.orders.detail.quantity")}: {item.quantity}</small></span></div><strong>{dzd(item.line_total)} دج</strong></div>)}</div><div className="summary-row total"><span>{tKey("admin.orders.detail.products_subtotal_only")}</span><strong>{dzd(order.total)} دج</strong></div><div className="delivery-note">{tKey("admin.orders.detail.the_amount_excludes_delivery_fees")}</div></AdminPanel>
  </>;
}
