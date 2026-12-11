import Image from "next/image";
import Link from "next/link";
import { Icon } from "@/components/ui/icon";
import { STORE_CONTACT_DEFAULTS, formatPhoneDisplay, getInternationalPhone } from "@/lib/store-contact";
import { translateKey } from "@/i18n";

type StoreFooterProps = { locale: "ar" | "fr" | "en" };

export function StoreFooter({ locale }: StoreFooterProps) {
  const tKey = (key: string) => translateKey(locale, key);

  return (
    <footer className="footer" id="footer">
      <div className="container">
        <div className="footer-grid">
          <div className="footer-brand-column">
            <Image
              src="/logo.svg"
              width={390}
              height={112}
              alt="MICROSTAR INFORMATIQUE"
              className="footer-logo"
            />
            <p>
              {tKey("layout.store_footer.computers_printing_supplies_and_office")}
            </p>
            <a className="footer-social-link" href={STORE_CONTACT_DEFAULTS.facebook_url} target="_blank" rel="noopener noreferrer">
              <Icon name="facebook" size={17} /> Facebook
            </a>
          </div>

          <div>
            <h3>{tKey("layout.store_footer.store_links")}</h3>
            <div className="footer-links">
              <Link href="/">{tKey("store.blog.detail.blog_article_client.home")}</Link>
              <Link href="/products">{tKey("store.products.all_products")}</Link>
              <Link href="/promotions">{tKey("layout.store_footer.promotions")}</Link>
              <Link href="/blog">{tKey("admin.blog.tech_blog")}</Link>
              <a href="/#contact">{tKey("layout.store_footer.contact_us")}</a>
            </div>
          </div>

          <div className="footer-contact-column">
            <h3>{tKey("layout.store_footer.contact_us_2")}</h3>
            <div className="footer-links">
              <a href={`tel:${getInternationalPhone(STORE_CONTACT_DEFAULTS.phone)}`}><Icon name="phone" size={15} /> {formatPhoneDisplay(STORE_CONTACT_DEFAULTS.phone)}</a>
              <a href={STORE_CONTACT_DEFAULTS.whatsapp_url} target="_blank" rel="noopener noreferrer"><Icon name="whatsapp" size={15} /> WhatsApp</a>
              <a href={`mailto:${STORE_CONTACT_DEFAULTS.email}`}><Icon name="mail" size={15} /> {STORE_CONTACT_DEFAULTS.email}</a>
              <a href={STORE_CONTACT_DEFAULTS.map_url} target="_blank" rel="noopener noreferrer"><Icon name="map" size={15} /> {tKey("layout.store_footer.our_store_in_tiaret")}</a>
            </div>
          </div>
        </div>

        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} MICROSTAR INFORMATIQUE</span>
          <span>{tKey("layout.store_footer.tiaret_algeria_all_rights_reserved")}</span>
          <Link href="/admin/login" className="footer-admin-bottom">{tKey("layout.store_footer.admin")}</Link>
        </div>
      </div>
    </footer>
  );
}
