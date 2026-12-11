import type { Metadata, Viewport } from "next";
import "./globals.css";
import { LocaleProvider } from "@/providers/locale-provider";

export const metadata: Metadata = {
  title: { default: "MICROSTAR INFORMATIQUE | Tiaret", template: "%s | MICROSTAR" },
  description: "Computer hardware, printing supplies and office equipment in Tiaret, Algeria.",
  icons: { icon: "/favicon.svg" },
};
export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#082d41" };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode; }>) {
  return (
    <html lang="en" dir="ltr" suppressHydrationWarning>
      <body>
        <LocaleProvider>{children}</LocaleProvider>
      </body>
    </html>
  );
}
