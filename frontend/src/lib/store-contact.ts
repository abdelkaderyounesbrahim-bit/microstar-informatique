export const STORE_CONTACT_DEFAULTS = {
  name: "MICROSTAR INFORMATIQUE",
  phone: "0798943931",
  email: "microstar14@yahoo.fr",
  address: "Route de Sougueur, Hôtel Bouazza, Tiaret, Algérie",
  map_url: "https://maps.app.goo.gl/oznHtwtzVtQjqjHZA",
  facebook_url: "https://www.facebook.com/share/19ySr3FoAJ/",
  whatsapp_url: "https://wa.me/213798943931",
} as const;

export function getInternationalPhone(phone: string) {
  const digits = phone.replace(/\D/g, "");
  if (digits.startsWith("213")) return `+${digits}`;
  if (digits.startsWith("0")) return `+213${digits.slice(1)}`;
  return `+213${digits}`;
}

export function formatPhoneDisplay(phone: string) {
  const digits = phone.replace(/\D/g, "");
  const local = digits.startsWith("213") ? `0${digits.slice(3)}` : digits;
  if (local.length === 10) return local.replace(/(\d{4})(\d{2})(\d{2})(\d{2})/, "$1 $2 $3 $4");
  return phone;
}
