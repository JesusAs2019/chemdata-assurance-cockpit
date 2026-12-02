"""
Phase 1 SEO & Structured Metadata Artifacts for energy.chemdataai.com
Module: chemdata-assurance-cockpit
Author: ChemData & AI Consulting
"""

from datetime import date

SITEMAP_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://energy.chemdataai.com/</loc>
    <lastmod>{date.today().isoformat()}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>1.0</priority>
  </url>
  <url>
    <loc>https://energy.chemdataai.com/sandbox</loc>
    <lastmod>{date.today().isoformat()}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.9</priority>
  </url>
  <url>
    <loc>https://energy.chemdataai.com/case-studies</loc>
    <lastmod>{date.today().isoformat()}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>
  <url>
    <loc>https://energy.chemdataai.com/blueprint</loc>
    <lastmod>{date.today().isoformat()}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>
</urlset>
"""

ROBOTS_TXT = """User-agent: *
Allow: /

Sitemap: https://energy.chemdataai.com/sitemap.xml
"""

JSON_LD_SCHEMA = {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    "name": "ChemData Sovereign Energy Assurance Gateway",
    "applicationCategory": "BusinessApplication",
    "operatingSystem": "Web, Cloud",
    "url": "https://energy.chemdataai.com",
    "description": (
        "Deterministic data engineering, ISO 14687 multi-impurity hydrogen telemetry gateways, "
        "and auditable Kimball Star Schema assurance for UK energy security."
    ),
    "provider": {
        "@type": "Organization",
        "name": "ChemData & AI Consulting",
        "url": "https://chemdataai.com",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": "48 Plumstead High Street",
            "addressLocality": "London",
            "postalCode": "SE18 1SL",
            "addressCountry": "GB",
        },
    },
}
