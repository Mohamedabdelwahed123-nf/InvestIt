import type { MetadataRoute } from "next";

import { HAS_EXCHANGE, SITE_URL } from "@/lib/features";

export default function sitemap(): MetadataRoute.Sitemap {
  const paths = ["", "/prix", ...(HAS_EXCHANGE ? ["/bourse"] : []), "/confidentialite"];
  return paths.map((path) => ({ url: `${SITE_URL}${path}` }));
}
