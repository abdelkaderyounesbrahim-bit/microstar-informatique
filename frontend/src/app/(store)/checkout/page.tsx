"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { dzd } from "@/lib/format";
import { useLocale } from "@/providers/locale-provider";
import type { Cart } from "@/types";

type CheckoutCart = Cart & { checkout_nonce: string };
type CheckoutResult = { reference: string };

type CheckoutForm = {
  first_name: string;
  last_name: string;
  phone: string;
  wilaya: string;
  municipality: string;
  address: string;
  customer_note: string;
};

const INITIAL_FORM: CheckoutForm = {
  first_name: "",
  last_name: "",
  phone: "",
  wilaya: "Tiaret",
  municipality: "",
  address: "",
  customer_note: "",
};

export default function CheckoutPage() {
  const { tKey } = useLocale();
  const router = useRouter();
  const [cart, setCart] = useState<CheckoutCart | null>(null);
  const [nonce, setNonce] = useState("");
  const [form, setForm] = useState<CheckoutForm>(INITIAL_FORM);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    api<CheckoutCart>("/checkout")
      .then((data) => {
        if (!active) return;
        setCart(data);
        setNonce(data.checkout_nonce);
      })
      .catch(() => {
        if (active) {
          setError(
            tKey("store.checkout.your_cart_is_empty_or"),
          );
        }
      });

    return () => {
      active = false;
    };
  }, [tKey]);

  const updateField = (key: keyof CheckoutForm, value: string) => {
    setForm((current) => ({ ...current, [key]: value }));
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;

    setBusy(true);
    setError("");

    try {
      const result = await api<CheckoutResult>("/checkout", {
        method: "POST",
        body: JSON.stringify({ ...form, checkout_nonce: nonce }),
      });
      // The checkout endpoint clears the server-side cart after creating the order.
      // Notify the persistent store layout immediately so header/mobile badges reset
      // without waiting for a refresh or a second cart request.
      window.dispatchEvent(new CustomEvent("microstar-cart-updated", { detail: 0 }));
      setCart(null);
      router.push(`/order/${encodeURIComponent(result.reference)}`);
    } catch (cause) {
      if (cause instanceof ApiError) {
        setError(
          typeof cause.detail === "string"
            ? cause.detail
            : tKey("store.checkout.check_the_information_you_entered"),
        );
      } else {
        setError(
          tKey("store.checkout.could_not_submit_the_order"),
        );
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="section">
      <div className="container narrow-container">
        <div className="page-title-row">
          <div>
            <span className="eyebrow">MICROSTAR / {tKey("store.eyebrow.checkout")}</span>
            <h1>{tKey("store.checkout.confirm_order")}</h1>
            <p>
              {tKey("store.checkout.enter_your_contact_and_delivery")}
            </p>
          </div>
        </div>

        {error && <div className="notice notice-error">{error}</div>}

        {cart && (
          <div className="surface checkout-card">
            <div className="checkout-summary">
              <span>{tKey("store.checkout.products_and_bundles_total")}</span>
              <strong>{dzd(cart.total)} دج</strong>
            </div>
            {cart.bundles.length > 0 && <div className="checkout-bundle-list">{cart.bundles.map((line) => <p key={line.bundle.id}><strong dir="rtl" lang="ar">{line.bundle.title}</strong> · {line.quantity} × {dzd(line.unit_price)} دج</p>)}</div>}

            <div className="delivery-note prominent">
              {tKey("store.checkout.note_the_displayed_amount_covers")}
            </div>

            <form className="form-grid" onSubmit={submit}>
              <div className="form-field">
                <label className="label" htmlFor="checkout-first-name">
                  {tKey("store.checkout.name")} *
                </label>
                <input
                  id="checkout-first-name"
                  required
                  autoComplete="given-name"
                  className="field"
                  value={form.first_name}
                  onChange={(event) => updateField("first_name", event.target.value)}
                />
              </div>

              <div className="form-field">
                <label className="label" htmlFor="checkout-last-name">
                  {tKey("store.checkout.last_name")} *
                </label>
                <input
                  id="checkout-last-name"
                  required
                  autoComplete="family-name"
                  className="field"
                  value={form.last_name}
                  onChange={(event) => updateField("last_name", event.target.value)}
                />
              </div>

              <div className="form-field">
                <label className="label" htmlFor="checkout-phone">
                  {tKey("store.checkout.phone_number")} *
                </label>
                <input
                  id="checkout-phone"
                  required
                  autoComplete="tel"
                  className="field"
                  type="tel"
                  inputMode="tel"
                  placeholder="0798 94 39 31"
                  value={form.phone}
                  onChange={(event) => updateField("phone", event.target.value)}
                />
              </div>

              <div className="form-field">
                <label className="label" htmlFor="checkout-wilaya">
                  {tKey("store.checkout.province")} *
                </label>
                <input
                  id="checkout-wilaya"
                  required
                  autoComplete="address-level1"
                  className="field"
                  value={form.wilaya}
                  onChange={(event) => updateField("wilaya", event.target.value)}
                />
              </div>

              <div className="form-field">
                <label className="label" htmlFor="checkout-municipality">
                  {tKey("store.checkout.municipality")} *
                </label>
                <input
                  id="checkout-municipality"
                  required
                  autoComplete="address-level2"
                  className="field"
                  value={form.municipality}
                  onChange={(event) => updateField("municipality", event.target.value)}
                />
              </div>

              <div className="form-field full">
                <label className="label" htmlFor="checkout-address">
                  {tKey("store.checkout.street_address")}
                </label>
                <input
                  id="checkout-address"
                  autoComplete="street-address"
                  className="field"
                  value={form.address}
                  onChange={(event) => updateField("address", event.target.value)}
                />
              </div>

              <div className="form-field full">
                <label className="label" htmlFor="checkout-note">
                  {tKey("store.checkout.additional_note")}
                </label>
                <textarea
                  id="checkout-note"
                  className="field"
                  rows={3}
                  value={form.customer_note}
                  onChange={(event) => updateField("customer_note", event.target.value)}
                />
              </div>

              <div className="form-field full">
                <button className="btn btn-teal w-full" type="submit" disabled={busy || !nonce}>
                  {busy
                    ? tKey("store.checkout.submitting_order")
                    : tKey("store.checkout.confirm_and_place_order")}
                </button>
              </div>
            </form>
          </div>
        )}
      </div>
    </section>
  );
}
