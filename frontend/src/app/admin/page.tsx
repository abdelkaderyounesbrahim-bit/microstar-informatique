"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { AdminPageTitle, AdminPanel, ErrorState, LoadingState, Table } from "@/components/admin/admin-primitives";
import { Icon } from "@/components/ui/icon";
import { api } from "@/lib/api";
import { dzd, shortDate } from "@/lib/format";
import { useLocale } from "@/providers/locale-provider";
import type { Order } from "@/types";

type DashboardData = {
  stats: { products: number; new_orders: number; orders_today: number; confirmed_orders: number };
  daily: { date: string; orders: number; value: string }[];
  recent_orders: Order[];
};

export default function AdminDashboard() {
  const { tKey } = useLocale();
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    api<DashboardData>("/admin/dashboard", { signal: controller.signal })
      .then(setData)
      .catch((cause) => {
        if (!(cause instanceof DOMException && cause.name === "AbortError")) {
          setError(tKey("admin.could_not_load_the_dashboard"));
        }
      });
    return () => controller.abort();
  }, [tKey]);

  const maxOrders = useMemo(() => Math.max(1, ...(data?.daily || []).map((day) => day.orders)), [data]);
  if (!data && !error) return <LoadingState />;
  if (error) return <ErrorState message={error} />;
  if (!data) return <LoadingState />;

  const stats = [
    { label: tKey("admin.orders_awaiting_confirmation"), value: data.stats.new_orders, href: "/admin/orders?status=new", icon: "receipt" as const, tone: "navy" },
    { label: tKey("admin.today_s_orders"), value: data.stats.orders_today, href: "/admin/orders", icon: "calendar" as const, tone: "teal" },
    { label: tKey("admin.published_products"), value: data.stats.products, href: "/admin/products", icon: "box" as const, tone: "sand" },
  ];

  return <>
    <AdminPageTitle title={tKey("admin.dashboard")} subtitle={tKey("admin.a_quick_overview_of_what")} action={<Link className="btn btn-teal" href="/admin/orders">{tKey("admin.open_orders")} <Icon name="arrow" size={15} /></Link>} />
    <div className="admin-dashboard-simple-stats">
      {stats.map((item) => <Link key={item.label} href={item.href} className={`admin-dashboard-simple-card ${item.tone}`}>
        <span className="admin-dashboard-simple-icon"><Icon name={item.icon} size={21} /></span>
        <span className="admin-dashboard-simple-label">{item.label}</span>
        <strong>{item.value}</strong>
      </Link>)}
    </div>
    <div className="admin-dashboard-simple-grid">
      <AdminPanel title={tKey("admin.order_activity_last_14_days")}>
        <div className="admin-dashboard-chart" role="img" aria-label={tKey("admin.orders_chart_for_the_last")}>
          {(data.daily || []).map((day) => <div className="admin-dashboard-chart-column" key={day.date} title={`${day.date} · ${day.orders} ${tKey("admin.orders")}`}>
            <div className="admin-dashboard-chart-track"><i style={{ height: `${Math.max(4, (day.orders / maxOrders) * 100)}%` }} /></div>
            <small>{day.date.slice(5)}</small>
          </div>)}
        </div>
        <div className="admin-dashboard-chart-legend"><span><i />{tKey("admin.orders_per_day")}</span><strong>{data.stats.confirmed_orders} {tKey("admin.confirmed_order")}</strong></div>
      </AdminPanel>
      <AdminPanel title={tKey("admin.latest_orders")} action={<Link href="/admin/orders" className="text-link">{tKey("store.view_all")} →</Link>}>
        {data.recent_orders.length ? <div className="dashboard-orders-responsive">
          <div className="admin-desktop-table"><Table><thead><tr><th>{tKey("admin.orders.order")}</th><th>{tKey("admin.orders.customer")}</th><th>{tKey("admin.orders.amount")}</th><th>{tKey("admin.orders.status")}</th></tr></thead>
            <tbody>{data.recent_orders.slice(0, 6).map((order) => <tr key={order.id}>
              <td><Link href={`/admin/orders/${order.id}`} className="table-link">{order.reference}</Link><small>{shortDate(order.created_at)}</small></td>
              <td>{order.first_name} {order.last_name}<small>{order.phone}</small></td>
              <td>{dzd(order.total)} دج</td>
              <td><span className={`status-badge ${order.status}`}>{order.status === "confirmed" ? tKey("admin.orders.confirmed_2") : order.status === "cancelled" ? tKey("admin.orders.cancelled_2") : tKey("admin.pending")}</span></td>
            </tr>)}</tbody></Table></div>
          <div className="admin-mobile-cards dashboard-mobile-order-cards">{data.recent_orders.slice(0, 6).map((order) => <article className="admin-mobile-data-card" key={order.id}>
            <div className="admin-mobile-card-head"><Link href={`/admin/orders/${order.id}`} className="table-link">{order.reference}</Link><span className={`status-badge ${order.status}`}>{order.status === "confirmed" ? tKey("admin.orders.confirmed_2") : order.status === "cancelled" ? tKey("admin.orders.cancelled_2") : tKey("admin.pending")}</span></div>
            <div className="admin-mobile-card-primary"><strong>{order.first_name} {order.last_name}</strong><small>{order.phone}</small></div>
            <div className="admin-mobile-card-grid"><div><small>{tKey("admin.orders.date")}</small><strong>{shortDate(order.created_at)}</strong></div><div><small>{tKey("admin.orders.amount")}</small><strong>{dzd(order.total)} دج</strong></div></div>
          </article>)}</div>
        </div> : <div className="admin-empty">{tKey("admin.there_are_no_orders_yet")}</div>}
      </AdminPanel>
    </div>
  </>;
}
