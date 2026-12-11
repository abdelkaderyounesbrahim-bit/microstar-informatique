"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { dateInput, dzd } from "@/lib/format";
import { useLocale } from "@/providers/locale-provider";
import {
  ActionButton,
  AdminPageTitle,
  AdminPanel,
  EmptyState,
  ErrorState,
} from "@/components/admin/admin-primitives";

type Product = {
  id: number;
  name: string;
  brand: string;
  price: string;
};

type Campaign = {
  id: number;
  title: string;
  description: string;
  banner_path: string;
  campaign_type: string;
  starts_at: string | null;
  ends_at: string | null;
  is_active: boolean;
  product_ids: number[];
  products: Product[];
};

type Bundle = {
  id: number;
  title: string;
  description: string;
  bundle_price: string;
  image_path: string;
  is_active: boolean;
  products: Product[];
};

type CampaignForm = {
  id: number | null;
  title: string;
  description: string;
  banner_path: string;
  campaign_type: string;
  starts_at: string;
  ends_at: string;
  is_active: boolean;
  product_ids: number[];
};

type BundleForm = {
  id: number | null;
  title: string;
  description: string;
  bundle_price: string;
  products: Product[];
  is_active: boolean;
};

const emptyCampaign: CampaignForm = {
  id: null,
  title: "",
  description: "",
  banner_path: "",
  campaign_type: "custom",
  starts_at: "",
  ends_at: "",
  is_active: true,
  product_ids: [],
};

const emptyBundle: BundleForm = {
  id: null,
  title: "",
  description: "",
  bundle_price: "",
  products: [],
  is_active: true,
};

export default function CampaignAdmin() {
  const { tKey } = useLocale();
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [bundles, setBundles] = useState<Bundle[]>([]);
  const [searchResults, setSearchResults] = useState<Product[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [campaignSearchResults, setCampaignSearchResults] = useState<Product[]>([]);
  const [campaignSearchQuery, setCampaignSearchQuery] = useState("");
  const [campaignSelectedProducts, setCampaignSelectedProducts] = useState<Product[]>([]);
  const [campaignForm, setCampaignForm] = useState<CampaignForm>(emptyCampaign);
  const [campaignBannerFile, setCampaignBannerFile] = useState<File | null>(null);
  const [bundleImageFile, setBundleImageFile] = useState<File | null>(null);
  const [bundleImagePath, setBundleImagePath] = useState("");
  const [bundleForm, setBundleForm] = useState<BundleForm>(emptyBundle);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const bannerPreview = useMemo(
    () => campaignBannerFile ? URL.createObjectURL(campaignBannerFile) : campaignForm.banner_path,
    [campaignBannerFile, campaignForm.banner_path],
  );
  const bundleImagePreview = useMemo(
    () => bundleImageFile ? URL.createObjectURL(bundleImageFile) : bundleImagePath,
    [bundleImageFile, bundleImagePath],
  );

  useEffect(() => {
    return () => {
      if (bannerPreview.startsWith("blob:")) URL.revokeObjectURL(bannerPreview);
      if (bundleImagePreview.startsWith("blob:")) URL.revokeObjectURL(bundleImagePreview);
    };
  }, [bannerPreview, bundleImagePreview]);

  useEffect(() => {
    let active = true;

    Promise.all([
      api<Campaign[]>("/admin/campaigns"),
      api<Bundle[]>("/admin/bundles"),
    ])
      .then(([campaignRows, bundleRows]) => {
        if (!active) return;
        setCampaigns(campaignRows);
        setBundles(bundleRows);
      })
      .catch(() => {
        if (active) setError(tKey("admin.campaigns.could_not_load_campaigns_and_bundles"));
      });

    return () => {
      active = false;
    };
  }, [refreshKey, tKey]);

  useEffect(() => {
    const term = searchQuery.trim();
    if (term.length < 2) {
      setSearchResults([]);
      return;
    }

    let active = true;
    const timer = window.setTimeout(() => {
      api<{ items: Product[]; }>(
        `/admin/products/search?q=${encodeURIComponent(term)}`,
      )
        .then((result) => {
          if (active) setSearchResults(result.items);
        })
        .catch(() => {
          if (active) setSearchResults([]);
        });
    }, 200);

    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [searchQuery]);



  useEffect(() => {
    const term = campaignSearchQuery.trim();
    if (term.length < 2) {
      setCampaignSearchResults([]);
      return;
    }
    let active = true;
    const timer = window.setTimeout(() => {
      api<{ items: Product[] }>(`/admin/products/search?q=${encodeURIComponent(term)}`)
        .then((result) => { if (active) setCampaignSearchResults(result.items); })
        .catch(() => { if (active) setCampaignSearchResults([]); });
    }, 200);
    return () => { active = false; window.clearTimeout(timer); };
  }, [campaignSearchQuery]);

  const reload = () => setRefreshKey((value) => value + 1);

  async function saveCampaign(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");

    try {
      const payload = {
        title: campaignForm.title.trim(),
        description: campaignForm.description.trim(),
        banner_path: campaignForm.banner_path,
        campaign_type: campaignForm.campaign_type,
        starts_at: campaignForm.starts_at || null,
        ends_at: campaignForm.ends_at || null,
        product_ids: campaignSelectedProducts.map((product) => product.id),
        is_active: campaignForm.is_active,
      };
      const path = campaignForm.id
        ? `/admin/campaigns/${campaignForm.id}`
        : "/admin/campaigns";

      const saved = await api<Campaign>(path, {
        method: campaignForm.id ? "PUT" : "POST",
        body: JSON.stringify(payload),
      });

      if (campaignBannerFile) {
        const formData = new FormData();
        formData.append("file", campaignBannerFile);
        await api<Campaign>(`/admin/campaigns/${saved.id}/banner`, {
          method: "POST",
          body: formData,
        });
      }

      setCampaignForm(emptyCampaign);
      setCampaignSelectedProducts([]);
      setCampaignSearchQuery("");
      setCampaignSearchResults([]);
      setCampaignBannerFile(null);
      setNotice(tKey("admin.campaigns.campaign_saved_successfully"));
      reload();
    } catch {
      setError(tKey("admin.campaigns.save_campaign_error"));
      reload();
    } finally {
      setBusy(false);
    }
  }

  async function saveBundle(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");

    try {
      const payload = {
        title: bundleForm.title,
        description: bundleForm.description,
        bundle_price: bundleForm.bundle_price,
        product_ids: bundleForm.products.map((product) => product.id),
        is_active: bundleForm.is_active,
      };
      const path = bundleForm.id
        ? `/admin/bundles/${bundleForm.id}`
        : "/admin/bundles";

      const saved = await api<Bundle>(path, {
        method: bundleForm.id ? "PUT" : "POST",
        body: JSON.stringify(payload),
      });
      if (bundleImageFile) {
        const formData = new FormData();
        formData.append("file", bundleImageFile);
        await api<Bundle>(`/admin/bundles/${saved.id}/image`, { method: "POST", body: formData });
      }

      setBundleForm(emptyBundle);
      setBundleImagePath("");
      setBundleImageFile(null);
      setSearchQuery("");
      setSearchResults([]);
      setNotice(tKey("admin.campaigns.bundle_saved_successfully"));
      reload();
    } catch {
      setError(tKey("admin.campaigns.save_bundle_error"));
    } finally {
      setBusy(false);
    }
  }

  function editCampaign(campaign: Campaign) {
    setCampaignForm({
      id: campaign.id,
      title: campaign.title,
      description: campaign.description,
      banner_path: campaign.banner_path,
      campaign_type: campaign.campaign_type || "custom",
      starts_at: dateInput(campaign.starts_at),
      ends_at: dateInput(campaign.ends_at),
      is_active: campaign.is_active,
      product_ids: campaign.product_ids || (campaign.products || []).map((product) => product.id),
    });
    setCampaignSelectedProducts(campaign.products || []);
    setCampaignBannerFile(null);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function editBundle(bundle: Bundle) {
    setBundleForm({
      id: bundle.id,
      title: bundle.title,
      description: bundle.description,
      bundle_price: bundle.bundle_price,
      products: bundle.products,
      is_active: bundle.is_active,
    });
    setBundleImagePath(bundle.image_path || "");
    setBundleImageFile(null);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function toggleCampaign(campaign: Campaign) {
    try {
      await api(`/admin/campaigns/${campaign.id}/toggle`, { method: "PATCH" });
      reload();
    } catch {
      setError(tKey("admin.campaigns.could_not_update_the_campaign_status"));
    }
  }

  async function toggleBundle(bundle: Bundle) {
    try {
      await api(`/admin/bundles/${bundle.id}/toggle`, { method: "PATCH" });
      reload();
    } catch {
      setError(tKey("admin.campaigns.could_not_update_the_bundle_status"));
    }
  }

  async function removeCampaign(campaign: Campaign) {
    if (!window.confirm(`${tKey("admin.campaigns.delete_campaign")} «${campaign.title}»?`)) return;
    try {
      await api(`/admin/campaigns/${campaign.id}`, { method: "DELETE" });
      if (campaignForm.id === campaign.id) {
        setCampaignForm(emptyCampaign);
        setCampaignBannerFile(null);
      }
      reload();
    } catch {
      setError(tKey("admin.campaigns.could_not_delete_the_campaign"));
    }
  }

  async function removeBundle(bundle: Bundle) {
    if (!window.confirm(`${tKey("admin.campaigns.delete_bundle")} «${bundle.title}»?`)) return;
    try {
      await api(`/admin/bundles/${bundle.id}`, { method: "DELETE" });
      if (bundleForm.id === bundle.id) { setBundleForm(emptyBundle); setBundleImagePath(""); setBundleImageFile(null); }
      reload();
    } catch {
      setError(tKey("admin.campaigns.could_not_delete_the_bundle"));
    }
  }

  function addCampaignProduct(product: Product) {
    setCampaignSelectedProducts((current) => current.some((item) => item.id === product.id) ? current : [...current, product]);
  }

  function addProduct(product: Product) {
    setBundleForm((current) => ({
      ...current,
      products: current.products.some((item) => item.id === product.id)
        ? current.products
        : [...current.products, product],
    }));
  }

  return (
    <>
      <AdminPageTitle
        title={tKey("admin.campaigns.campaigns_and_bundles")}
        subtitle={tKey("admin.campaigns.page_intro")}
      />

      {notice && <p className="notice">{notice}</p>}
      {error && <ErrorState message={error} />}

      <div className="admin-two-column">
        <AdminPanel title={campaignForm.id ? tKey("admin.campaigns.edit_campaign") : tKey("admin.campaigns.new_campaign")}>
          <form className="stack-form" onSubmit={saveCampaign}>
            <label>
              {tKey("admin.campaigns.campaign_template")}
              <select className="field" value={campaignForm.campaign_type} onChange={(event) => {
                const type = event.target.value;
                const templates: Record<string, { title: string; description: string }> = {
                  ramadan: { title: "عروض رمضان", description: "عروض خاصة بمناسبة شهر رمضان المبارك على مجموعة مختارة من منتجات MICROSTAR." },
                  back_to_school: { title: "العودة إلى المدارس", description: "جهّز عامك الدراسي بالحواسيب والطابعات واللوازم المكتبية بأسعار مميزة." },
                  summer: { title: "عروض الصيف", description: "اكتشف تخفيضات الصيف على الحواسيب والملحقات وتجهيزات المكتب." },
                  black_friday: { title: "عروض الجمعة السوداء", description: "تخفيضات محدودة على منتجات مختارة من MICROSTAR بمناسبة الجمعة السوداء." },
                  year_end: { title: "تخفيضات نهاية السنة", description: "اختم السنة بعروض مميزة على أجهزة الإعلام الآلي والملحقات." },
                  custom: { title: "", description: "" },
                };
                const preset = templates[type] || templates.custom;
                setCampaignForm(current => ({ ...current, campaign_type: type, title: preset.title || current.title, description: preset.description || current.description }));
              }}>
                <option value="custom">{tKey("admin.campaigns.custom")}</option>
                <option value="ramadan">{tKey("admin.campaigns.ramadan")}</option>
                <option value="back_to_school">{tKey("admin.campaigns.back_to_school")}</option>
                <option value="summer">{tKey("admin.campaigns.summer")}</option>
                <option value="black_friday">{tKey("admin.campaigns.black_friday")}</option>
                <option value="year_end">{tKey("admin.campaigns.year_end")}</option>
              </select>
            </label>
            <label>
              {tKey("admin.campaigns.campaign_name")}
              <input
                className="field editorial-arabic-field"
                dir="rtl"
                lang="ar"
                required
                maxLength={180}
                value={campaignForm.title}
                onChange={(event) =>
                  setCampaignForm({ ...campaignForm, title: event.target.value })
                }
                placeholder="عروض العودة إلى المدارس"
              />
            </label>
            <label>
              {tKey("admin.campaigns.description")}
              <textarea
                className="field editorial-arabic-field"
                dir="rtl"
                lang="ar"
                maxLength={3000}
                value={campaignForm.description}
                onChange={(event) =>
                  setCampaignForm({
                    ...campaignForm,
                    description: event.target.value,
                  })
                }
              />
            </label>
            <div className="campaign-banner-uploader">
              <span className="label">{tKey("admin.campaigns.campaign_banner_image")}</span>
              {bannerPreview ? (
                <div className="campaign-banner-preview"><img src={bannerPreview} alt={tKey("admin.campaigns.campaign_banner_preview")} /></div>
              ) : (
                <label className="campaign-banner-drop">
                  <span>＋</span>
                  <strong>{tKey("admin.campaigns.choose_a_campaign_image")}</strong>
                  <small>JPG · PNG · WebP — Max 5 MB</small>
                  <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => setCampaignBannerFile(event.target.files?.[0] || null)} />
                </label>
              )}
              {bannerPreview && (
                <label className="campaign-banner-change">
                  {tKey("admin.campaigns.change_campaign_image")}
                  <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => setCampaignBannerFile(event.target.files?.[0] || null)} />
                </label>
              )}
              <small className="admin-hint">{tKey("admin.campaigns.banner_help")}</small>
            </div>
            <div className="campaign-product-picker">
              <span className="label">{tKey("admin.campaigns.products_included_in_the_campaign")} <strong className="campaign-selected-count">({campaignSelectedProducts.length})</strong></span>
              <input className="field" value={campaignSearchQuery} onChange={(event) => setCampaignSearchQuery(event.target.value)} placeholder={tKey("admin.campaigns.search_by_product_name_brand_or_sku")} />
              {campaignSearchResults.length > 0 && <div className="campaign-product-results">{campaignSearchResults.map((product) => (
                <button type="button" className="picker-search-result" key={product.id} onClick={() => addCampaignProduct(product)}>
                  <span><strong>{product.name}</strong><small>{product.brand}</small></span><b>+ {dzd(product.price)} دج</b>
                </button>
              ))}</div>}
              <small className="admin-hint">{tKey("admin.campaigns.products_help")}</small>
              <div className="campaign-selected-products">{campaignSelectedProducts.map((product) => (
                <div className="picker-selected" key={product.id}>{product.name}<button type="button" aria-label={`${tKey("admin.campaigns.remove")} ${product.name}`} onClick={() => setCampaignSelectedProducts((current) => current.filter((item) => item.id !== product.id))}>×</button></div>
              ))}</div>
            </div>
            <label>
              {tKey("admin.campaigns.start_date")}
              <input
                className="field"
                type="datetime-local"
                value={campaignForm.starts_at}
                onChange={(event) =>
                  setCampaignForm({
                    ...campaignForm,
                    starts_at: event.target.value,
                  })
                }
              />
            </label>
            <label>
              {tKey("admin.campaigns.end_date")}
              <input
                className="field"
                type="datetime-local"
                value={campaignForm.ends_at}
                onChange={(event) =>
                  setCampaignForm({
                    ...campaignForm,
                    ends_at: event.target.value,
                  })
                }
              />
            </label>
            <label className="campaign-active-check">
              <input type="checkbox" checked={campaignForm.is_active} onChange={(event) => setCampaignForm({ ...campaignForm, is_active: event.target.checked })} />
              <span>{tKey("admin.campaigns.campaign_status_help")}</span>
            </label>
            <div className="campaign-form-action-row">
              <button type="submit" className="btn btn-teal" disabled={busy}>
                {campaignForm.id ? tKey("admin.campaigns.save_changes") : tKey("admin.campaigns.save_campaign")}
              </button>
              {campaignForm.id && (
                <button
                  type="button"
                  className="btn btn-outline"
                  onClick={() => { setCampaignForm(emptyCampaign); setCampaignSelectedProducts([]); setCampaignBannerFile(null); }}
                >
                  {tKey("admin.campaigns.cancel_editing")}
                </button>
              )}
            </div>
          </form>

          <div className="admin-list-v2">
            {campaigns.map((campaign) => (
              <div className="admin-list-row campaign-admin-row" key={campaign.id}>
                {campaign.banner_path ? <img src={campaign.banner_path} alt="" /> : <span className="campaign-admin-placeholder">✦</span>}
                <div className="campaign-admin-copy">
                  <strong dir="rtl" lang="ar">{campaign.title}</strong>
                  <small>{campaign.starts_at ? dateInput(campaign.starts_at) : tKey("admin.campaigns.no_start_date")} — {campaign.ends_at ? dateInput(campaign.ends_at) : tKey("admin.campaigns.no_end_date")} · {(campaign.products || []).length} {tKey("admin.campaigns.products")}</small>
                  <span className={`status-badge ${campaign.is_active ? "confirmed" : "cancelled"}`}>{campaign.is_active ? tKey("admin.campaigns.active") : tKey("admin.campaigns.inactive")}</span>
                </div>
                <div className="table-actions">
                  <ActionButton onClick={() => editCampaign(campaign)}>
                    {tKey("admin.campaigns.edit")}
                  </ActionButton>
                  <ActionButton onClick={() => toggleCampaign(campaign)}>
                    {campaign.is_active ? tKey("admin.campaigns.disable") : tKey("admin.campaigns.enable")}
                  </ActionButton>
                  <ActionButton danger onClick={() => removeCampaign(campaign)}>
                    {tKey("admin.campaigns.delete")}
                  </ActionButton>
                </div>
              </div>
            ))}
            {!campaigns.length && <EmptyState message={tKey("admin.campaigns.no_campaigns_yet")} />}
          </div>
        </AdminPanel>

        <AdminPanel title={bundleForm.id ? tKey("admin.campaigns.edit_bundle") : tKey("admin.campaigns.create_a_special_price_bundle")}>
          <form className="stack-form" onSubmit={saveBundle}>
            <label>
              {tKey("admin.campaigns.bundle_name")}
              <input
                className="field editorial-arabic-field"
                dir="rtl"
                lang="ar"
                required
                maxLength={180}
                value={bundleForm.title}
                onChange={(event) =>
                  setBundleForm({ ...bundleForm, title: event.target.value })
                }
                placeholder="مثال: باقة المكتب المتكاملة"
              />
            </label>
            <label>
              {tKey("admin.campaigns.description")}
              <textarea
                className="field editorial-arabic-field"
                dir="rtl"
                lang="ar"
                maxLength={3000}
                value={bundleForm.description}
                onChange={(event) =>
                  setBundleForm({
                    ...bundleForm,
                    description: event.target.value,
                  })
                }
              />
            </label>
            <label>
              {tKey("admin.campaigns.bundle_price_dzd")}
              <input
                className="field"
                type="number"
                min="0"
                max="9999999999.99"
                step="0.01"
                required
                value={bundleForm.bundle_price}
                onChange={(event) =>
                  setBundleForm({
                    ...bundleForm,
                    bundle_price: event.target.value,
                  })
                }
              />
            </label>
            <div className="bundle-image-uploader">
              <span className="label">{tKey("admin.campaigns.bundle_cover_image")}</span>
              {bundleImagePreview ? <div className="bundle-image-preview"><img src={bundleImagePreview} alt={tKey("admin.campaigns.bundle_image_preview")} /><button type="button" className="category-image-remove" onClick={async () => {
                if (bundleImageFile) { setBundleImageFile(null); return; }
                if (!bundleForm.id || !bundleImagePath) { setBundleImagePath(""); return; }
                try { const updated = await api<Bundle>(`/admin/bundles/${bundleForm.id}/image`, { method: "DELETE" }); setBundleImagePath(updated.image_path || ""); reload(); }
                catch { setError(tKey("admin.campaigns.could_not_remove_the_bundle_image")); }
              }} aria-label={tKey("admin.campaigns.remove_bundle_image")}>×</button></div> : <label className="campaign-banner-drop"><span>＋</span><strong>{tKey("admin.campaigns.choose_a_bundle_image")}</strong><small>JPG · PNG · WebP — Max 5 MB</small><input type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => setBundleImageFile(event.target.files?.[0] || null)} /></label>}
              {bundleImagePreview && <label className="campaign-banner-change">{tKey("admin.campaigns.change_bundle_image")}<input type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => setBundleImageFile(event.target.files?.[0] || null)} /></label>}
            </div>
            <label>
              {tKey("admin.campaigns.search_products")}
              <input
                className="field"
                value={searchQuery}
                onChange={(event) => setSearchQuery(event.target.value)}
                placeholder={tKey("admin.campaigns.product_name_brand_or_sku")}
              />
            </label>

            {searchResults.map((product) => (
              <button
                type="button"
                className="picker-search-result"
                key={product.id}
                onClick={() => addProduct(product)}
              >
                <span>
                  <strong>{product.name}</strong>
                  <small>{product.brand}</small>
                </span>
                <b>+ {dzd(product.price)} DZD</b>
              </button>
            ))}

            <p>{bundleForm.products.length} {tKey("admin.campaigns.products_selected_at_least_two_required")}</p>
            {bundleForm.products.map((product) => (
              <div className="picker-selected" key={product.id}>
                {product.name}
                <button
                  type="button"
                  aria-label={`${tKey("admin.campaigns.remove")} ${product.name}`}
                  onClick={() =>
                    setBundleForm((current) => ({
                      ...current,
                      products: current.products.filter(
                        (item) => item.id !== product.id,
                      ),
                    }))
                  }
                >
                  ×
                </button>
              </div>
            ))}

            <label className="campaign-active-check">
              <input type="checkbox" checked={bundleForm.is_active} onChange={(event) => setBundleForm({ ...bundleForm, is_active: event.target.checked })} />
              <span>{tKey("admin.campaigns.the_bundle_is_active_and_visible_to_customers")}</span>
            </label>
            <div className="bundle-form-action-row">
              <button
                type="submit"
                className="btn btn-teal"
                disabled={busy || bundleForm.products.length < 2}
              >
                {bundleForm.id ? tKey("admin.campaigns.save_bundle_changes") : tKey("admin.campaigns.save_bundle")}
              </button>
              {bundleForm.id && (
                <button
                  type="button"
                  className="btn btn-outline"
                  onClick={() => setBundleForm(emptyBundle)}
                >
                  {tKey("admin.campaigns.cancel_editing")}
                </button>
              )}
            </div>
          </form>

          <div className="admin-list-v2">
            {bundles.map((bundle) => (
              <div className="admin-list-row bundle-admin-row" key={bundle.id}>
                {bundle.image_path ? <img src={bundle.image_path} alt="" /> : <span className="campaign-admin-placeholder">▦</span>}
                <span>
                  <strong dir="rtl" lang="ar">{bundle.title}</strong>
                  <small>
                    {bundle.products.length} {tKey("admin.campaigns.products")} · {dzd(bundle.bundle_price)} DZD
                    · {bundle.is_active ? tKey("admin.campaigns.active") : tKey("admin.campaigns.bundle_inactive")}
                  </small>
                </span>
                <div className="table-actions">
                  <ActionButton onClick={() => editBundle(bundle)}>
                    {tKey("admin.campaigns.edit")}
                  </ActionButton>
                  <ActionButton onClick={() => toggleBundle(bundle)}>
                    {bundle.is_active ? tKey("admin.campaigns.disable") : tKey("admin.campaigns.enable")}
                  </ActionButton>
                  <ActionButton danger onClick={() => removeBundle(bundle)}>
                    {tKey("admin.campaigns.delete")}
                  </ActionButton>
                </div>
              </div>
            ))}
            {!bundles.length && <EmptyState message={tKey("admin.campaigns.no_bundles_yet")} />}
          </div>
        </AdminPanel>
      </div>
    </>
  );
}
