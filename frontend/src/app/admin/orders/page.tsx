"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, downloadPdf } from "@/lib/api";
import type { Order, PageResult } from "@/types";
import { useLocale } from "@/providers/locale-provider";
import { dzd, shortDate } from "@/lib/format";
import { AdminPageTitle, AdminPanel, AdminSearch, Table } from "@/components/admin/admin-primitives";
import { Icon } from "@/components/ui/icon";

type OrderStatusFilter = "" | "new" | "confirmed" | "cancelled";

export default function OrdersAdmin() {
  const { tKey } = useLocale();
  const [data, setData] = useState<PageResult<Order> | null>(null);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<OrderStatusFilter>("");
  const [wilaya, setWilaya] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [loading, setLoading] = useState(true);
  const [printing, setPrinting] = useState(false);
  const [error, setError] = useState("");
  const [filtersOpen, setFiltersOpen] = useState(false);

  const queryString = useMemo(() => {
    const params = new URLSearchParams();
    if (q.trim()) params.set("q", q.trim());
    if (status) params.set("status", status);
    if (wilaya.trim()) params.set("wilaya", wilaya.trim());
    if (from) params.set("date_from", from);
    if (to) params.set("date_to", to);
    return params.toString();
  }, [q, status, wilaya, from, to]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setLoading(true);
      setError("");
      api<PageResult<Order>>(`/admin/orders?${queryString}`, { signal: controller.signal })
        .then((result) => setData(result))
        .catch((cause) => {
          if (cause instanceof DOMException && cause.name === "AbortError") return;
          setError(tKey("admin.orders.could_not_load_orders_check"));
        })
        .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    }, 180);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [queryString, tKey]);

  const printFilteredOrders = useCallback(async () => {
    if (from && to && from > to) {
      setError(tKey("admin.orders.the_start_date_must_be"));
      return;
    }
    setPrinting(true);
    setError("");
    try {
      const suffix = [status || "all", from || "all", to || "all"].join("-");
      await downloadPdf(`/admin/orders/print-pdf${queryString ? `?${queryString}` : ""}`, `MICROSTAR-orders-${suffix}.pdf`);
    } catch {
      setError(tKey("admin.orders.could_not_generate_the_pdf"));
    } finally {
      setPrinting(false);
    }
  }, [from, to, queryString, status, tKey]);

  const clearFilters = () => { setQ(""); setStatus(""); setWilaya(""); setFrom(""); setTo(""); };

  return (
    <>
      <AdminPageTitle
        title={tKey("admin.orders.orders")}
        subtitle={tKey("admin.orders.filter_orders_by_status_and")}
        action={
          <div className="orders-title-actions">
            <button type="button" className="btn btn-outline" onClick={() => setFiltersOpen((open) => !open)} aria-expanded={filtersOpen} aria-controls="orders-filter-panel">
              <Icon name="filter" size={16} />
              {filtersOpen ? tKey("admin.orders.hide_search_and_filters") : tKey("admin.orders.show_search_and_filters")}
            </button>
            <button type="button" className="btn btn-teal" onClick={printFilteredOrders} disabled={printing}>
              <Icon name="printer" size={16} />
              {printing ? tKey("admin.orders.preparing_pdf") : tKey("admin.orders.print_results")}
            </button>
          </div>
        }
      />

      {filtersOpen && <AdminPanel title={tKey("admin.orders.search_and_filters")}>
        <div id="orders-filter-panel" className="orders-filter-grid">
          <AdminSearch value={q} onChange={setQ} placeholder={tKey("admin.orders.order_number_name_phone")} />
          <select className="field" value={status} onChange={(event) => setStatus(event.target.value as OrderStatusFilter)} aria-label={tKey("admin.orders.order_status")}>
            <option value="">{tKey("admin.orders.all_statuses")}</option>
            <option value="new">{tKey("admin.orders.pending_not_confirmed")}</option>
            <option value="confirmed">{tKey("admin.orders.confirmed")}</option>
            <option value="cancelled">{tKey("admin.orders.cancelled")}</option>
          </select>
          <input className="field" value={wilaya} onChange={(event) => setWilaya(event.target.value)} placeholder={tKey("store.checkout.province")} />
          <label className="orders-date-field"><span>{tKey("admin.orders.from_date")}</span><input className="field" type="date" value={from} onChange={(event) => setFrom(event.target.value)} /></label>
          <label className="orders-date-field"><span>{tKey("admin.orders.to_date")}</span><input className="field" type="date" value={to} onChange={(event) => setTo(event.target.value)} /></label>
          <button type="button" className="btn btn-outline" onClick={clearFilters}>{tKey("admin.orders.clear_filters")}</button>
        </div>
        <div className="orders-filter-summary">
          <strong>{data?.total ?? 0}</strong> {tKey("admin.orders.order_matching_the_filters")}
          {loading && <span className="orders-loading-dot" aria-label={tKey("admin.orders.loading")} />}
        </div>
      </AdminPanel>}

      {error && <div className="notice notice-error" role="alert">{error}</div>}

      <AdminPanel title={tKey("admin.orders.order_list")}>
        {data && data.items.length > 0 ? (
          <div className="orders-responsive-list">
            <div className="admin-desktop-table">
              <Table>
                <thead><tr>
                  <th>{tKey("admin.orders.order")}</th><th>{tKey("admin.orders.customer")}</th><th>{tKey("admin.orders.detail.phone")}</th>
                  <th>{tKey("admin.orders.municipality_province")}</th><th>{tKey("admin.orders.date")}</th><th>{tKey("admin.orders.amount")}</th><th>{tKey("admin.orders.status")}</th><th>{tKey("admin.orders.view")}</th>
                </tr></thead>
                <tbody>{data.items.map((order) => (
                  <tr key={order.id}>
                    <td><strong>{order.reference}</strong></td>
                    <td>{order.first_name} {order.last_name}</td>
                    <td><a href={`tel:${order.phone}`} className="table-link">{order.phone}</a></td>
                    <td>{order.municipality}<small>{order.wilaya}</small></td>
                    <td>{shortDate(order.created_at)}</td>
                    <td>{dzd(order.total)} دج</td>
                    <td><span className={`status-badge ${order.status}`}>{order.status === "new" || order.status === "contacted" ? tKey("admin.orders.pending") : order.status === "confirmed" ? tKey("admin.orders.confirmed_2") : tKey("admin.orders.cancelled_2")}</span></td>
                    <td><Link href={`/admin/orders/${order.id}`} className="btn btn-small btn-outline">{tKey("admin.orders.details")}</Link></td>
                  </tr>
                ))}</tbody>
              </Table>
            </div>
            <div className="admin-mobile-cards order-mobile-cards">
              {data.items.map((order) => (
                <article className="admin-mobile-data-card order-mobile-card" key={order.id}>
                  <div className="admin-mobile-card-head"><strong>{order.reference}</strong><span className={`status-badge ${order.status}`}>{order.status === "new" || order.status === "contacted" ? tKey("admin.orders.pending") : order.status === "confirmed" ? tKey("admin.orders.confirmed_2") : tKey("admin.orders.cancelled_2")}</span></div>
                  <div className="admin-mobile-card-primary"><strong>{order.first_name} {order.last_name}</strong><a href={`tel:${order.phone}`} className="table-link">{order.phone}</a></div>
                  <div className="admin-mobile-card-grid">
                    <div><small>{tKey("admin.orders.municipality_province")}</small><strong>{order.municipality}, {order.wilaya}</strong></div>
                    <div><small>{tKey("admin.orders.date")}</small><strong>{shortDate(order.created_at)}</strong></div>
                    <div><small>{tKey("admin.orders.amount")}</small><strong>{dzd(order.total)} دج</strong></div>
                  </div>
                  <Link href={`/admin/orders/${order.id}`} className="btn btn-small btn-outline admin-mobile-card-action">{tKey("admin.orders.details")}</Link>
                </article>
              ))}
            </div>
          </div>
        ) : !loading ? (
          <div className="admin-empty">{tKey("admin.orders.no_orders_match_these_filters")}</div>
        ) : (
          <div className="admin-empty">{tKey("admin.orders.loading_orders")}</div>
        )}
      </AdminPanel>
    </>
  );
}
