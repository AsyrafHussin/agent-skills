---
title: Retired Google Rich Results
impact: MEDIUM
impactDescription: "Stops work and audit findings on rich results Google no longer shows"
tags: structured-data, rich-results, deprecated, audit
---

## Retired Google Rich Results

**Impact: MEDIUM (Stops work and audit findings on rich results Google no longer shows)**

Google has removed several rich result features from Search and deleted their documentation. Markup for them is still valid Schema.org and does no harm, but it no longer produces anything in Google Search. Do not add it for that reason, and do not report it as missing in an audit. Check the Search Gallery before promising any rich result.

## Incorrect

```html
<!-- ❌ Adding markup for features Google no longer shows -->
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "WebSite",
  "name": "Acme Corp",
  "url": "https://acme.com/",
  "potentialAction": {
    "@type": "SearchAction",
    "target": "https://acme.com/search?q={search_term_string}",
    "query-input": "required name=search_term_string"
  }
}
</script>

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "HowTo",
  "name": "How to reset your password",
  "step": [{ "@type": "HowToStep", "text": "Open Settings and choose Security." }]
}
</script>
```

```
❌ Audit output
FAIL  pages/help.blade.php:1  Missing FAQPage schema: add it to get FAQ rich results
FAIL  layouts/app.blade.php:12  Missing SearchAction: add it to get a sitelinks search box
```

**Problems:**
- The sitelinks search box was removed in November 2024, so `SearchAction` does nothing for it
- HowTo rich results were removed in September 2023 on both desktop and mobile
- The audit sends developers to build features Google no longer shows, and promises results that cannot happen

## Correct

Retired or narrowed Google Search features (from the Search Central documentation updates log):

| Feature | Status in Google Search | Date |
|---------|------------------------|------|
| How-to (`HowTo`) | Removed on desktop and mobile; docs removed | September 2023 |
| Sitelinks search box (`WebSite` + `SearchAction`) | No longer available; docs removed | November 2024 |
| Breadcrumbs (`BreadcrumbList`) | Still supported, but shown on desktop only, not mobile | January 2025 |
| Course info, estimated salary, learning video, special announcement, vehicle listing | No longer shown; docs removed | September 2025 |
| Dataset (`Dataset`) | Used only by Dataset Search, not Google Search results | November 2025 |
| Practice problem | No longer shown; docs removed | January 2026 |
| FAQ (`FAQPage`) | No longer shown from 7 May 2026; docs removed | June 2026 |

```
✅ Audit output
N/A  pages/help.blade.php  FAQPage markup present: valid Schema.org, but Google no longer shows FAQ rich results
PASS layouts/app.blade.php:12  WebSite schema with name and url on the home page (site name)
```

```html
<!-- ✅ Keep WebSite schema for the site name; no SearchAction -->
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "WebSite",
  "name": "Acme Corp",
  "alternateName": "Acme",
  "url": "https://acme.com/"
}
</script>
```

**Benefits:**
- Structured data work goes to features Google still supports (check the Search Gallery first)
- Audits stop reporting false failures for retired features
- Existing valid markup can stay in place; removing it is optional cleanup, not an SEO fix

Reference: [Google Search Central - Documentation updates](https://developers.google.com/search/updates) · [Search Gallery](https://developers.google.com/search/docs/appearance/structured-data/search-gallery)
