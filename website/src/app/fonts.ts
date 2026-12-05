import { Archivo } from "next/font/google";

// One variable family set three ways (Security Print world):
// expanded caps for display, normal for text, condensed caps for microtext/serials.
// next/font downloads at build time and self-hosts: visitors never contact Google.
export const archivo = Archivo({
  subsets: ["latin", "latin-ext"],
  axes: ["wdth"],
  display: "swap",
  variable: "--font-archivo",
});
