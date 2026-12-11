"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { ErrorState } from "@/components/admin/admin-primitives";
import { Button } from "@/components/ui/button";
import { api, ApiError } from "@/lib/api";
import { useLocale } from "@/providers/locale-provider";
import type { Brand, Category, Product } from "@/types";

type ProductFormProps = { productId?: number };
type ListResponse<T> = { items: T[] };

export function ProductForm({ productId }: ProductFormProps) {
  const { t, tKey } = useLocale();
  const router = useRouter();
  const [product, setProduct] = useState<Product | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [brands, setBrands] = useState<Brand[]>([]);
  const [brand, setBrand] = useState("");
  const [busy, setBusy] = useState(false);
  const [optionsError, setOptionsError] = useState("");
  const [productError, setProductError] = useState("");
  const [error, setError] = useState("");
  const imageInputRef = useRef<HTMLInputElement>(null);
  const [selectedImage, setSelectedImage] = useState<File | null>(null);
  const [imagePreview, setImagePreview] = useState("");

  useEffect(() => {
    if (!selectedImage) {
      setImagePreview(product?.image_url || "");
      return;
    }
    const objectUrl = URL.createObjectURL(selectedImage);
    setImagePreview(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [selectedImage, product?.image_url]);

  useEffect(() => {
    let active = true;
    setProduct(null);
    setOptionsError("");
    setProductError("");

    Promise.all([
      api<ListResponse<Category>>("/admin/categories"),
      api<ListResponse<Brand>>("/admin/brands"),
    ])
      .then(([categoryResponse, brandResponse]) => {
        if (!active) return;
        setCategories(categoryResponse.items);
        setBrands(brandResponse.items.filter((item) => item.is_active));
      })
      .catch(() => {
        if (active) {
          setOptionsError(
            tKey("admin.components.product_form.could_not_load_categories_and"),
          );
        }
      });

    if (productId) {
      api<Product>(`/admin/products/${productId}`)
        .then((data) => {
          if (!active) return;
          setProduct(data);
          setBrand(data.brand || "");
        })
        .catch(() => {
          if (active) {
            setProductError(
              tKey("admin.components.product_form.could_not_load_product_data"),
            );
          }
        });
    }

    return () => {
      active = false;
    };
  }, [productId, t, tKey]);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;

    const formElement = event.currentTarget;
    const formData = new FormData(formElement);
    const featuredInput = formElement.elements.namedItem("is_featured");
    const activeInput = formElement.elements.namedItem("is_active");

    formData.set("brand", brand);
    formData.set(
      "is_featured",
      featuredInput instanceof HTMLInputElement && featuredInput.checked ? "true" : "false",
    );
    formData.set(
      "is_active",
      activeInput instanceof HTMLInputElement && activeInput.checked ? "true" : "false",
    );

    setBusy(true);
    setError("");

    try {
      await api(`/admin/products${productId ? `/${productId}` : ""}`, {
        method: productId ? "PUT" : "POST",
        body: formData,
      });
      router.push("/admin/products");
      router.refresh();
    } catch (caught) {
      const detail = caught instanceof ApiError
        ? (typeof caught.detail === "string" ? caught.detail : caught.message)
        : "";
      const imageMessages: Record<string, [string, string]> = {
        image_empty: ["ملف الصورة فارغ. اختر صورة أخرى.", "Le fichier image est vide. Choisissez une autre image."],
        image_too_large: ["حجم الصورة يتجاوز الحد المسموح في إعدادات الخادم.", "L'image dépasse la taille maximale autorisée par le serveur."],
        image_mime_unsupported: ["نوع الصورة غير مدعوم. استخدم JPG أو JPEG أو PNG أو WebP.", "Type d'image non pris en charge. Utilisez JPG, JPEG, PNG ou WebP."],
        image_mime_mismatch: ["امتداد الصورة أو نوعها لا يطابق محتواها. أعد حفظ الصورة بصيغة JPEG أو PNG.", "Le type déclaré ne correspond pas au contenu. Réenregistrez l'image en JPEG ou PNG."],
        image_format_unsupported: ["صيغة الصورة غير مدعومة. استخدم JPG أو PNG أو WebP.", "Format non pris en charge. Utilisez JPG, PNG ou WebP."],
        image_dimensions: ["أبعاد الصورة كبيرة أو غير صالحة.", "Les dimensions de l'image sont trop grandes ou invalides."],
        image_decode_failed: ["تعذرت قراءة الصورة. قد يكون ملف JPEG تالفاً؛ افتحه وأعد حفظه.", "Impossible de lire l'image. Le fichier JPEG est peut-être endommagé ; ouvrez-le puis réenregistrez-le."],
        image_webp_encode_failed: ["تعذر تحويل الصورة إلى WebP على الخادم. تحقق من تثبيت دعم WebP في Pillow.", "Le serveur n'a pas pu convertir l'image en WebP. Vérifiez la prise en charge WebP de Pillow."],
        image_storage_failed: ["تعذر حفظ ملف الصورة على الخادم. تحقق من مساحة التخزين وصلاحيات المجلد.", "Le serveur n'a pas pu enregistrer le fichier image. Vérifiez l'espace disque et les permissions."],
      };
      const translated = imageMessages[detail];
      if (translated) {
        setError(t(translated[0], translated[1]));
      } else {
        setError(
          t(
            detail ? `تعذر حفظ المنتج: ${detail}` : "تعذر حفظ المنتج. تحقق من الحقول ثم أعد المحاولة.",
            detail ? `Impossible d'enregistrer le produit : ${detail}` : "Impossible d'enregistrer le produit. Vérifiez les champs puis réessayez.",
          ),
        );
      }
    } finally {
      setBusy(false);
    }
  };

  if (productId && !product && !productError) {
    return (
      <div className="admin-empty">
        {tKey("store.product.detail.product_detail_client.loading_product")}
      </div>
    );
  }

  if (productId && productError) {
    return (
      <div className="admin-panel-v2">
        <ErrorState message={productError} />
        <button type="button" className="btn btn-outline" onClick={() => router.back()}>
          {tKey("admin.components.admin_primitives.back")}
        </button>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="admin-panel-v2 admin-form-v2">
      {optionsError && <ErrorState message={optionsError} />}
      {error && <ErrorState message={error} />}

      <div className="admin-form-grid-v2">
        <div>
          <label className="label" htmlFor="product-name-ar">
            {tKey("admin.components.product_form.product_name_in_arabic")} *
          </label>
          <input id="product-name-ar" name="name_ar" className="field" required maxLength={180}
            defaultValue={product?.name_ar || ""} />
        </div>
        <div>
          <label className="label" htmlFor="product-name-latin">
            {tKey("admin.components.product_form.product_name_in_latin_characters")} *
          </label>
          <input id="product-name-latin" name="name_latin" className="field" required maxLength={180}
            defaultValue={product?.name_latin || product?.name || ""} />
          <small className="admin-hint">{tKey("admin.components.product_form.name_usage_hint")}</small>
        </div>

        <div>
          <label className="label" htmlFor="product-brand">
            {tKey("store.products.brand")}
          </label>
          <input
            id="product-brand"
            className="field"
            list="brand-options"
            value={brand}
            onChange={(event) => setBrand(event.target.value)}
            placeholder={tKey("admin.components.product_form.search_for_or_enter_a")}
          />
          <datalist id="brand-options">
            {brands.map((item) => (
              <option key={item.id} value={item.name} />
            ))}
          </datalist>
        </div>

        <div>
          <label className="label" htmlFor="product-sku">{tKey("admin.components.product_form.sku_reference")}</label>
          <input
            id="product-sku"
            className="field"
            name="sku"
            defaultValue={product?.sku || ""}
          />
        </div>

        <div>
          <label className="label" htmlFor="product-category">
            {tKey("store.products.category")}
          </label>
          <select
            id="product-category"
            className="field"
            name="category_id"
            defaultValue={product?.category_id ?? ""}
          >
            <option value="">{tKey("admin.components.product_form.uncategorized")}</option>
            {categories.map((item) => (
              <option value={item.id} key={item.id}>
                {item.name_ar || item.name_fr || item.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="label" htmlFor="product-price">
            {tKey("admin.components.product_form.current_price_dzd")} *
          </label>
          <input
            id="product-price"
            className="field"
            type="number"
            name="price"
            min="0"
            step="0.01"
            required
            defaultValue={product?.base_price ?? product?.price ?? ""}
          />
        </div>

        <div>
          <label className="label" htmlFor="product-compare-price">
            {tKey("admin.components.product_form.previous_price_optional")}
          </label>
          <input
            id="product-compare-price"
            className="field"
            type="number"
            name="compare_at_price"
            min="0"
            step="0.01"
            defaultValue={product?.compare_at_price ?? ""}
          />
        </div>

        <div className="full">
          <label className="label" htmlFor="product-short-description">
            {tKey("admin.components.product_form.short_description")}
          </label>
          <input
            id="product-short-description"
            className="field"
            name="short_description"
            defaultValue={product?.short_description || ""}
          />
        </div>

        <div className="full">
          <label className="label" htmlFor="product-description">
            {tKey("admin.components.product_form.full_description")}
          </label>
          <textarea
            id="product-description"
            className="field"
            name="description"
            rows={5}
            defaultValue={product?.description || ""}
          />
        </div>

        <div className="full product-image-uploader">
          <span className="label">{tKey("admin.components.product_form.product_image")}</span>
          <input
            ref={imageInputRef}
            id="product-image"
            className="product-image-file-input"
            type="file"
            name="image"
            accept=".jpg,.jpeg,image/jpeg,image/jpg,image/pjpeg,image/png,image/webp"
            onChange={(event) => setSelectedImage(event.target.files?.[0] || null)}
          />
          {imagePreview ? (
            <>
              <div className="product-image-upload-preview">
                <img src={imagePreview} alt={tKey("admin.components.product_form.product_image_preview")} />
                <div>
                  <strong>{selectedImage ? selectedImage.name : tKey("admin.components.product_form.current_image")}</strong>
                  <small>JPG · PNG · WebP — Max 5 MB</small>
                </div>
              </div>
              <div className="product-image-upload-actions">
                <button type="button" className="category-image-change" onClick={() => imageInputRef.current?.click()}>
                  {tKey("admin.blog.change_image")}
                </button>
                {selectedImage && (
                  <button type="button" className="btn btn-outline btn-small" onClick={() => {
                    setSelectedImage(null);
                    if (imageInputRef.current) imageInputRef.current.value = "";
                  }}>
                    {tKey("admin.components.product_form.cancel_new_image")}
                  </button>
                )}
              </div>
            </>
          ) : (
            <button type="button" className="category-image-drop product-image-empty-pick" onClick={() => imageInputRef.current?.click()}>
              <span className="product-upload-icon">＋</span>
              <strong>{tKey("admin.components.product_form.no_image_selected_yet")}</strong>
              <small>{tKey("admin.components.product_form.click_here_to_choose_a")} · JPG · PNG · WebP — Max 5 MB</small>
            </button>
          )}
        </div>

        <div className="form-checks">
          <label>
            <input
              type="checkbox"
              name="is_featured"
              value="true"
              defaultChecked={product?.is_featured || false}
            />
            {tKey("admin.components.product_form.featured_product")}
          </label>
          <label>
            <input
              type="checkbox"
              name="is_active"
              value="true"
              defaultChecked={product?.is_active ?? true}
            />
            {tKey("admin.components.product_form.visible_in_the_store")}
          </label>
        </div>
      </div>

      <div className="admin-form-actions">
        <Button variant="teal" disabled={busy || (Boolean(productId) && !product)}>
          {busy ? tKey("admin.blog.saving") : tKey("admin.components.product_form.save_product")}
        </Button>
        <button type="button" className="btn btn-outline" onClick={() => router.back()}>
          {tKey("admin.blog.cancel")}
        </button>
      </div>
    </form>
  );
}
