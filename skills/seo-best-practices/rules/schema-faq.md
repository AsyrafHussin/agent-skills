---
title: FAQ Page Schema Markup
impact: LOW
impactDescription: "Informational: Google no longer shows FAQ rich results (since 7 May 2026)"
tags: faq, schema-org, structured-data, deprecated
---

## FAQ Page Schema Markup

**Impact: LOW (Informational: Google no longer shows FAQ rich results (since 7 May 2026))**

Google deprecated the FAQ rich result. It stopped appearing in Google Search on 7 May 2026, and Google removed its FAQ structured data documentation on 15 June 2026. `FAQPage` is still valid Schema.org vocabulary, so existing markup does no harm and other consumers may still read it. Do not add it expecting an expandable FAQ result in Google, and do not report missing FAQ markup as an SEO failure.

## Incorrect

```html
<!-- ❌ FAQPage markup added only to win an FAQ rich result, for questions the page does not show -->
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "Why is our framework the best choice?",
      "acceptedAnswer": { "@type": "Answer", "text": "Marketing copy that appears nowhere on the page." }
    }
  ]
}
</script>

<!-- The visible content is different from the markup -->
<div class="faq-section">
  <h2>Frequently Asked Questions</h2>

  <div class="faq-item">
    <h3>What is Laravel?</h3>
    <p>Laravel is a PHP web application framework with expressive, elegant syntax.</p>
  </div>

  <div class="faq-item">
    <h3>Is Laravel free?</h3>
    <p>Yes, Laravel is open-source and free to use under the MIT license.</p>
  </div>

  <div class="faq-item">
    <h3>What PHP version does Laravel 13 require?</h3>
    <p>Laravel 13 requires PHP 8.3 or higher.</p>
  </div>
</div>
```

**Problems:**
- Google no longer shows FAQ rich results, so markup added for that reason has no payoff in Google Search
- The marked-up question is not visible on the page, which goes against Google's structured data guidelines ("Don't mark up content that is not visible to readers of the page")
- An audit that flags "missing FAQ schema" as a FAIL sends work to a feature that no longer exists

## Correct

```html
<!-- ✅ If you keep FAQPage markup: it describes exactly the questions and answers shown on the page -->
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "What is Laravel?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Laravel is a PHP web application framework with expressive, elegant syntax. It provides tools for routing, authentication, database management, and more, making it one of the most popular frameworks for building modern web applications."
      }
    },
    {
      "@type": "Question",
      "name": "Is Laravel free?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Yes, Laravel is open-source and free to use under the MIT license. You can use it for personal and commercial projects without any licensing fees."
      }
    },
    {
      "@type": "Question",
      "name": "What PHP version does Laravel 13 require?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Laravel 13 requires PHP 8.3 or higher. It is recommended to use the latest stable PHP release for optimal performance and security."
      }
    }
  ]
}
</script>
```

```php
{{-- ✅ Laravel Blade generating FAQ schema from a $faqs collection --}}
{{-- $faqs is a collection of objects with ->question and ->answer properties --}}

@php
$faqSchema = [
    '@context' => 'https://schema.org',
    '@type' => 'FAQPage',
    'mainEntity' => $faqs->map(fn ($faq) => [
        '@type' => 'Question',
        'name' => $faq->question,
        'acceptedAnswer' => [
            '@type' => 'Answer',
            'text' => strip_tags($faq->answer),
        ],
    ])->values()->all(),
];
@endphp

<script type="application/ld+json">
    {!! json_encode($faqSchema, JSON_UNESCAPED_SLASHES | JSON_HEX_TAG | JSON_PRETTY_PRINT) !!}
</script>

{{-- Visible FAQ content must match the schema --}}
<section class="faq-section">
    <h2>Frequently Asked Questions</h2>
    @foreach ($faqs as $faq)
        <details>
            <summary>{{ $faq->question }}</summary>
            <div>{!! $faq->answer !!}</div>
        </details>
    @endforeach
</section>
```

```tsx
// ✅ Inertia/React FAQ page with schema markup
import { Head } from '@inertiajs/react';

interface Faq {
  id: number;
  question: string;
  answer: string;
}

interface FaqPageProps {
  faqs: Faq[];
  title: string;
  description: string;
}

function stripHtml(html: string): string {
  return html.replace(/<[^>]*>/g, '');
}

export default function FaqPage({ faqs, title, description }: FaqPageProps) {
  const faqSchema = {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: faqs.map((faq) => ({
      '@type': 'Question',
      name: faq.question,
      acceptedAnswer: {
        '@type': 'Answer',
        text: stripHtml(faq.answer),
      },
    })),
  };

  return (
    <>
      <Head>
        <title>{title}</title>
        <meta head-key="description" name="description" content={description} />
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(faqSchema).replace(/</g, '\\u003c') }}
        />
      </Head>

      <section className="faq-section">
        <h2>Frequently Asked Questions</h2>
        {faqs.map((faq) => (
          <details key={faq.id}>
            <summary>{faq.question}</summary>
            <div dangerouslySetInnerHTML={{ __html: faq.answer }} />
          </details>
        ))}
      </section>
    </>
  );
}
```

**Benefits:**
- Visible questions and answers help readers whether or not any search feature uses them
- Markup that matches the visible content stays within Google's structured data guidelines
- Existing `FAQPage` markup can stay: it is valid Schema.org and is not an error, it just no longer produces a Google rich result
- The `acceptedAnswer.text` uses `strip_tags` to provide clean plaintext for the schema while the visible HTML can use rich formatting

> **History:** In August 2023 Google limited FAQ rich results to well-known, authoritative government and health websites. On 8 May 2026 it added a deprecation notice (no longer shown from 7 May 2026), and on 15 June 2026 it removed the FAQ documentation. In audits, treat FAQ markup as informational (N/A), never as PASS/FAIL for Google rich results.

Reference: [Google Search Central - Documentation updates (FAQ rich result removed)](https://developers.google.com/search/updates) · [Schema.org FAQPage](https://schema.org/FAQPage)
