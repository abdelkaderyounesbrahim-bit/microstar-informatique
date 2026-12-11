export type Locale = "ar" | "fr" | "en";
export interface Category {
  id: number; name: string; name_ar: string; name_latin?: string; name_fr?: string; name_en?: string; slug: string;
  description: string; image_path?: string; sort_order: number; is_active: boolean; product_count?: number;
}
export interface Brand { id: number; name: string; is_active: boolean; created_at?: string; legacy?: boolean; }
export interface Product {
  id: number; name: string; name_ar?: string; name_latin?: string; name_fr?: string; name_en?: string; slug: string; sku: string; brand: string;
  short_description: string; description: string; price: string; base_price: string;
  compare_at_price: string | null; discount_percent: number; is_discounted: boolean;
  applied_offer_type?: "percent" | "fixed" | null; applied_offer_value?: string | null;
  image_url: string; category: Category | null; category_id: number | null;
  is_featured: boolean; is_active: boolean; popular_quantity: number; view_count: number; seo_title: string; seo_description: string;
}
export interface Offer {
  id: number; title: string; description: string; discount_type: "percent" | "fixed";
  discount_value: string; starts_at: string | null; ends_at: string | null;
  is_active: boolean; is_current: boolean; product_ids: number[]; category_id: number | null; category_ids?: number[]; category_name: string; is_flash_deal: boolean;
  products: { id: number; name: string; brand: string; sku: string; }[];
  preview_products?: { id: number; name: string; brand: string; sku: string; }[];
  product_count?: number;
}
export interface CartLine { product: Product; quantity: number; unit_price: string; line_total: string; }
export interface BundleCartLine { bundle: { id: number; title: string; description: string; bundle_price: string; products: { id: number; name: string; brand: string; price: string; image: string }[] }; quantity: number; unit_price: string; line_total: string; }
export interface Cart { items: CartLine[]; bundles: BundleCartLine[]; count: number; total: string; currency: "DZD"; delivery_fee_included: false; }
export interface OrderItem { id: number; product_id: number | null; product_name: string; sku: string; quantity: number; unit_price: string; line_total: string; image_url?: string; bundle_id?: number | null; bundle_snapshot?: string; }
export interface Order {
  id: number; reference: string; first_name: string; last_name: string; phone: string;
  wilaya: string; municipality: string; address: string; customer_note: string;
  subtotal: string; total: string; status: "new" | "contacted" | "confirmed" | "cancelled";
  created_at: string; internal_note?: string; items?: OrderItem[];
}
export interface PageResult<T> { items: T[]; total: number; page: number; page_size: number; }

export interface BlogPost { id: number; title: string; slug: string; excerpt: string; content: string; cover_image: string; meta_title: string; meta_description: string; is_published: boolean; published_at: string | null; created_at: string; updated_at: string; }
