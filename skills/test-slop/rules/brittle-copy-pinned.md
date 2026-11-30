---
title: Assert the Translation Key or the Data, Not the Sentence
impact: MEDIUM
impactDescription: "Pinning a full sentence from the lang file breaks the test on every wording change and checks nothing about the logic"
tags: brittle, change-detector, i18n, copy, translations
---

## Assert the Translation Key or the Data, Not the Sentence

**Impact: MEDIUM (Pinning a full sentence from the lang file breaks the test on every wording change and checks nothing about the logic)**

`assertSee('Your withdrawal of $50.00 is on its way and should arrive in 1-3 working days.')` fails when someone fixes a typo, although nothing about the feature changed. The logic is which message was chosen and which values went into it. Wording belongs to the dictionary and its own checks (every key in every language, matching placeholders), not to feature tests.

Exception: a test whose *subject* is the wording (a legal clause that must read exactly so, a product name that must never be translated) keeps the sentence, once, in one place.

## Incorrect

```php
// ❌ The whole sentence, copied from en.json
it('tells the member the withdrawal is on its way', function () {
    $this->actingAs($this->member)->post('/withdrawals', ['amount' => '50.00'])
        ->assertSessionHas('success', 'Your withdrawal of $50.00 is on its way and should arrive in 1-3 working days.');
});
```

**Why it's slop:**
- A copy edit in `en.json` turns a working feature red
- The assertion is on English only; the French string can be missing and this passes

## Correct

```php
// ✅ The key chosen and the values given to it
it('tells the member the withdrawal is on its way, with the amount', function () {
    $this->actingAs($this->member)->post('/withdrawals', ['amount' => '50.00'])
        ->assertSessionHas('success', __('withdrawal.on_its_way', ['amount' => '$50.00']));
});

// ✅ The dictionary checked once, for every key and language (a separate test)
it('has every key in every language with the same placeholders', function () {
    $en = json_decode(file_get_contents(lang_path('en.json')), true);
    $fr = json_decode(file_get_contents(lang_path('fr.json')), true);

    expect(array_keys($fr))->toEqualCanonicalizing(array_keys($en));
    foreach ($en as $key => $text) {
        preg_match_all('/:\w+/', $text, $a);
        preg_match_all('/:\w+/', $fr[$key], $b);
        expect($b[0])->toEqualCanonicalizing($a[0], $key);
    }
});
```

**Why it's better:**
- The feature test fails if the wrong message or the wrong amount is used, and never on a copy edit
- Missing translations are caught for every key, not for the few sentences someone pinned

## Verdict

STRENGTHEN (swap the literal for `__('key', [...])` or a data assertion). Keep the literal only when the wording is the subject, and then once.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## exact-copy/,/^$/p'    # literals that also appear in lang/*.json
```

Reference: [Laravel — Localization](https://laravel.com/docs/13.x/localization) · Internal: [`brittle-source-grep`](brittle-source-grep.md)
