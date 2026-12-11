"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import type { Category } from "@/types";
import { useLocale } from "@/providers/locale-provider";
import {
  ActionButton,
  AdminPageTitle,
  AdminPanel,
  AdminSearch,
  EmptyState,
} from "@/components/admin/admin-primitives";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";

type CategoryForm = {
  name_ar: string;
  name_latin: string;
  description: string;
  sort_order: number;
};

const emptyForm: CategoryForm = {
  name_ar: "",
  name_latin: "",
  description: "",
  sort_order: 0,
};

export default function CategoriesAdmin() {
  const { t, tKey } = useLocale();
  const [items, setItems] = useState<Category[]>([]);
  const [query, setQuery] = useState("");
  const [form, setForm] = useState<CategoryForm>(emptyForm);
  const [editing, setEditing] = useState<number | null>(null);
  const [selectedImage, setSelectedImage] = useState<File | null>(null);
  const [currentImage, setCurrentImage] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [refresh, setRefresh] = useState(0);

  const imagePreview = useMemo(
    () => selectedImage ? URL.createObjectURL(selectedImage) : currentImage,
    [selectedImage, currentImage],
  );

  useEffect(() => {
    return () => {
      if (imagePreview.startsWith("blob:")) URL.revokeObjectURL(imagePreview);
    };
  }, [imagePreview]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      api<{ items: Category[] }>(`/admin/categories?q=${encodeURIComponent(query)}`, {
        signal: controller.signal,
      })
        .then((result) => setItems(result.items))
        .catch((cause) => {
          if (!(cause instanceof DOMException && cause.name === "AbortError")) {
            setError(tKey("admin.categories.could_not_load_categories"));
          }
        });
    }, 180);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [query, refresh, t, tKey]);

  function resetForm() {
    setForm(emptyForm);
    setEditing(null);
    setSelectedImage(null);
    setCurrentImage("");
    setError("");
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");

    try {
      const saved = await api<Category>(`/admin/categories${editing ? `/${editing}` : ""}`, {
        method: editing ? "PUT" : "POST",
        body: JSON.stringify(form),
      });

      if (selectedImage) {
        const upload = new FormData();
        upload.append("file", selectedImage);
        await api<Category>(`/admin/categories/${saved.id}/image`, {
          method: "POST",
          body: upload,
        });
      }

      setNotice(tKey("admin.categories.category_saved_successfully"));
      resetForm();
      setRefresh((value) => value + 1);
    } catch {
      setError(tKey("admin.categories.could_not_save_the_category"));
      setRefresh((value) => value + 1);
    } finally {
      setBusy(false);
    }
  }

  function edit(category: Category) {
    setEditing(category.id);
    setForm({
      name_ar: category.name_ar || category.name,
      name_latin: category.name_latin || category.name_fr || category.name,
      description: category.description || "",
      sort_order: category.sort_order || 0,
    });
    setCurrentImage(category.image_path || "");
    setSelectedImage(null);
    setError("");
    setNotice("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function remove(category: Category) {
    if (!window.confirm(t(`حذف التصنيف «${category.name}»؟ ستبقى المنتجات دون تصنيف.`, `Supprimer « ${category.name} » ? Les produits resteront sans catégorie.`))) return;
    try {
      await api(`/admin/categories/${category.id}`, { method: "DELETE" });
      setNotice(tKey("admin.categories.category_deleted"));
      if (editing === category.id) resetForm();
      setRefresh((value) => value + 1);
    } catch {
      setError(tKey("admin.categories.could_not_delete_the_category"));
    }
  }

  async function removeImage() {
    if (selectedImage) {
      setSelectedImage(null);
      return;
    }
    if (!editing || !currentImage) {
      setCurrentImage("");
      setSelectedImage(null);
      return;
    }
    try {
      const updated = await api<Category>(`/admin/categories/${editing}/image`, { method: "DELETE" });
      setCurrentImage(updated.image_path || "");
      setSelectedImage(null);
      setRefresh((value) => value + 1);
    } catch {
      setError(tKey("admin.categories.could_not_delete_the_category_2"));
    }
  }

  return (
    <>
      <AdminPageTitle
        title={tKey("admin.categories.categories")}
        subtitle={tKey("admin.categories.create_categories_add_images_and")}
      />

      {notice && <div className="notice category-notice">{notice}</div>}
      {error && <div className="notice notice-error">{error}</div>}

      <div className="admin-two-column category-admin-layout">
        <AdminPanel title={editing ? tKey("admin.categories.edit_category") : tKey("admin.categories.add_category")}>
          <form className="stack-form" onSubmit={save}>
            <label className="category-field-label">
              {tKey("admin.categories.name_in_arabic")} *
              <input className="field" required maxLength={120} value={form.name_ar} onChange={(event) => setForm({ ...form, name_ar: event.target.value })} />
            </label>
            <label className="category-field-label">
              {tKey("admin.categories.name_in_latin_characters")} *
              <input className="field" required maxLength={120} value={form.name_latin} onChange={(event) => setForm({ ...form, name_latin: event.target.value })} />
            </label>
            <label className="category-field-label">
              {tKey("store.product.detail.product_detail_client.description")}
              <textarea className="field" rows={3} maxLength={1000} value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} />
            </label>
            <label className="category-field-label">
              {tKey("admin.categories.display_order")}
              <input className="field" type="number" min="0" max="10000" value={form.sort_order} onChange={(event) => setForm({ ...form, sort_order: Number(event.target.value) })} />
            </label>

            <div className="category-image-uploader">
              <span className="label">{tKey("admin.categories.category_image")}</span>
              {imagePreview ? (
                <div className="category-image-preview">
                  <img src={imagePreview} alt={tKey("admin.categories.category_image_preview")} />
                  <button type="button" className="category-image-remove" onClick={removeImage} aria-label={tKey("admin.blog.remove_image")}><Icon name="trash" size={15} /></button>
                </div>
              ) : (
                <label className="category-image-drop">
                  <Icon name="image" size={25} />
                  <strong>{tKey("admin.categories.choose_a_category_image")}</strong>
                  <small>JPG · PNG · WebP — Max 5 MB</small>
                  <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => setSelectedImage(event.target.files?.[0] || null)} />
                </label>
              )}
              {imagePreview && (
                <label className="category-image-change">
                  {tKey("admin.blog.change_image")}
                  <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => setSelectedImage(event.target.files?.[0] || null)} />
                </label>
              )}
            </div>

            <div className="flex gap-2 flex-wrap">
              <Button variant="teal" disabled={busy}>{busy ? tKey("admin.blog.saving") : (editing ? tKey("admin.blog.save_changes") : tKey("admin.categories.add_category_2"))}</Button>
              {editing && <button type="button" className="btn btn-outline" onClick={resetForm}>{tKey("admin.blog.cancel")}</button>}
            </div>
          </form>
        </AdminPanel>

        <AdminPanel title={tKey("admin.categories.saved_categories")}>
          <AdminSearch value={query} onChange={setQuery} placeholder={tKey("admin.categories.search_for_a_category")} />
          <div className="category-admin-list">
            {items.map((category) => (
              <article className="category-admin-row" key={category.id}>
                {category.image_path ? <img src={category.image_path} alt="" /> : <span className="category-admin-placeholder"><Icon name="grid" /></span>}
                <div className="category-admin-row-copy">
                  <strong>{category.name_ar || category.name}</strong>
                  <small>{category.name_latin || category.name} · {category.product_count ?? 0} {tKey("store.product")}</small>
                  <span className={`status-badge ${category.is_active ? "confirmed" : "cancelled"}`}>{category.is_active ? tKey("admin.categories.active") : tKey("admin.categories.inactive")}</span>
                </div>
                <div className="table-actions category-admin-actions">
                  <ActionButton onClick={() => edit(category)}>{tKey("admin.blog.edit")}</ActionButton>
                  <ActionButton danger onClick={() => remove(category)}>{tKey("admin.blog.delete")}</ActionButton>
                </div>
              </article>
            ))}
            {!items.length && <EmptyState message={tKey("admin.categories.no_matching_categories_found")} />}
          </div>
        </AdminPanel>
      </div>
    </>
  );
}
