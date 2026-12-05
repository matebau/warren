import type { MetadataRoute } from "next";
import { locales } from "@/i18n/config";
import { ROUTE_PATHS, localizedUrl } from "@/lib/site";

export default function sitemap(): MetadataRoute.Sitemap {
  return locales.flatMap((locale) =>
    ROUTE_PATHS.map((path) => ({
      url: localizedUrl(locale, path),
      lastModified: new Date(),
    })),
  );
}
