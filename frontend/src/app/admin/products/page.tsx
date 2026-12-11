"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { PageResult, Product } from "@/types";
import { useLocale } from "@/providers/locale-provider";
import { dzd } from "@/lib/format";
import { AdminPageTitle, AdminSearch, AdminPanel, Table, ActionButton } from "@/components/admin/admin-primitives";
import { Icon } from "@/components/ui/icon";

export default function ProductsAdmin() {
  const { tKey } = useLocale();
  const [data, setData] = useState<PageResult<Product> | null>(null);
  const [q, setQ] = useState("");
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      api<PageResult<Product>>(`/admin/products?q=${encodeURIComponent(q)}`, { signal: controller.signal })
        .then(setData)
        .catch((error) => { if (!(error instanceof DOMException && error.name === "AbortError")) console.error(error); });
    }, 220);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [q, refresh]);

  const remove = async (id: number) => {
    if (!confirm(tKey("admin.products.delete_this_product"))) return;
    await api(`/admin/products/${id}`, { method: "DELETE" });
    setRefresh((value) => value + 1);
  };

  const toggle = async (id: number) => {
    await api(`/admin/products/${id}/toggle`, { method: "PATCH" });
    setRefresh((value) => value + 1);
  };

  const statusLabel = (product: Product) => product.is_active ? tKey("admin.categories.active") : tKey("admin.products.hidden");

  return <>
    <AdminPageTitle title={tKey("store.brands.detail.brand_landing_client.products")} subtitle={tKey("admin.products.manage_the_product_catalogue_prices")} action={<Link className="btn btn-teal" href="/admin/products/new"><Icon name="plus" />{tKey("admin.products.add_product")}</Link>} />
    <div className="admin-toolbar-v2"><AdminSearch value={q} onChange={setQ} placeholder={tKey("admin.products.search_by_name_brand_or")} /><span className="admin-result-count">{data?.total ?? 0} {tKey("store.product")}</span></div>
    <AdminPanel>
      {data && <div className="products-responsive-list">
        <div className="admin-desktop-table">
          <Table><thead><tr><th>{tKey("admin.products.image")}</th><th>{tKey("admin.products.product")}</th><th>{tKey("store.products.brand")}</th><th>{tKey("admin.products.price")}</th><th>{tKey("store.products.category")}</th><th>{tKey("admin.products.status")}</th><th>{tKey("admin.products.actions")}</th></tr></thead>
            <tbody>{data.items.map((product) => <tr key={product.id}>
              <td><img className="admin-product-thumbnail" src={product.image_url || "/product-placeholder.svg"} alt={product.name} loading="lazy" /></td>
              <td><strong>{product.name}</strong><small>{product.sku}</small></td>
              <td>{product.brand || "—"}</td>
              <td>{dzd(product.price)} دج{product.compare_at_price && <small className="old-price">{dzd(product.compare_at_price)} دج</small>}</td>
              <td>{product.category?.name || "—"}</td>
              <td><span className={`status-badge ${product.is_active ? "confirmed" : "cancelled"}`}>{statusLabel(product)}</span></td>
              <td><div className="table-actions"><Link className="btn btn-small btn-outline" href={`/admin/products/${product.id}`}>{tKey("admin.blog.edit")}</Link><ActionButton onClick={() => toggle(product.id)}>{product.is_active ? tKey("store.products.hide") : tKey("admin.brands.show")}</ActionButton><ActionButton danger onClick={() => remove(product.id)}>{tKey("admin.blog.delete")}</ActionButton></div></td>
            </tr>)}</tbody>
          </Table>
        </div>
        <div className="admin-mobile-cards product-mobile-cards">
          {data.items.map((product) => <article className="admin-mobile-data-card product-mobile-card" key={product.id}>
            <div className="product-mobile-card-head">
              <img src={product.image_url || "/product-placeholder.svg"} alt={product.name} loading="lazy" />
              <div><strong>{product.name}</strong><small>{product.sku}</small><span className={`status-badge ${product.is_active ? "confirmed" : "cancelled"}`}>{statusLabel(product)}</span></div>
            </div>
            <div className="admin-mobile-card-grid">
              <div><small>{tKey("store.products.brand")}</small><strong>{product.brand || "—"}</strong></div>
              <div><small>{tKey("admin.products.price")}</small><strong>{dzd(product.price)} دج</strong></div>
              <div><small>{tKey("store.products.category")}</small><strong>{product.category?.name || "—"}</strong></div>
            </div>
            <div className="product-mobile-actions">
              <Link className="btn btn-small btn-outline" href={`/admin/products/${product.id}`}><Icon name="edit" size={14}/>{tKey("admin.blog.edit")}</Link>
              <button type="button" className="btn btn-small btn-outline" onClick={() => void toggle(product.id)}>{product.is_active ? tKey("store.products.hide") : tKey("admin.brands.show")}</button>
              <button type="button" className="btn btn-small btn-danger" onClick={() => void remove(product.id)}><Icon name="trash" size={14}/>{tKey("admin.blog.delete")}</button>
            </div>
          </article>)}
        </div>
        {!data.items.length && <div className="admin-empty">{tKey("admin.products.no_products_found")}</div>}
      </div>}
      {!data && <div className="admin-empty">{tKey("admin.components.admin_primitives.loading")}</div>}
    </AdminPanel>
  </>;
}
