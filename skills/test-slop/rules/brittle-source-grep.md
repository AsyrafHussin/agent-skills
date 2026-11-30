---
title: Do Not Grep Source Files in Feature Tests
impact: MEDIUM
impactDescription: "A test that reads a .jsx or .php file as text breaks on a rename and passes when the code is wrong but the string is there"
tags: brittle, change-detector, source-scan, arch-tests, lint
---

## Do Not Grep Source Files in Feature Tests

**Impact: MEDIUM (A test that reads a .jsx or .php file as text breaks on a rename and passes when the code is wrong but the string is there)**

`file_get_contents(resource_path('js/Pages/Wallet.jsx'))` followed by `toContain('formatMoney(')` is how an agent "tests" a frontend it cannot run. It is a change-detector: moving the call into a component breaks it, and a commented-out call passes it. There are two honest replacements: test the behaviour (the page props, a component test, a browser test), or, when the rule really is about the source ("no `dd()` in app/", "controllers never use the DB facade"), write it as an architecture test or a lint rule that understands code.

## Incorrect

```php
// ❌ Text search over a component file
it('formats the balance on the wallet page', function () {
    $source = file_get_contents(resource_path('js/Pages/Wallet.jsx'));

    expect($source)->toContain('formatMoney(balance)');
});

// ❌ A code rule written as a grep
it('never dumps in app code', function () {
    foreach (File::allFiles(app_path()) as $file) {
        expect(file_get_contents($file))->not->toContain('dd(');
    }
});
```

**Why it's slop:**
- The first passes with `// formatMoney(balance)` and fails after a harmless extract-component refactor
- The second matches `odd(` and `add(`, and misses `dump(`

## Correct

```php
// ✅ Behaviour: the server sends the formatted value the page shows
it('sends the wallet page the balance formatted as money', function () {
    $member = Member::factory()->withBalance('1234.5')->create();

    $this->actingAs($member)->get('/wallet')
        ->assertInertia(fn ($page) => $page->where('balance.formatted', '$1,234.50'));
});

// ✅ A code rule as an architecture test (Pest arch plugin)
arch('no debugging calls in app code')
    ->expect(['dd', 'dump', 'ray', 'var_dump'])
    ->not->toBeUsed();

arch('controllers do not use the DB facade')
    ->expect('App\Http\Controllers')
    ->not->toUse('Illuminate\Support\Facades\DB');
```

**Why it's better:**
- The behaviour test fails when the user would see the wrong number, wherever the formatting lives
- Arch tests read code as code: function calls and imports, not substrings

## Verdict

STRENGTHEN into a behaviour test, or MOVE into an `arch()` test / lint rule. Keep a text check only for files that are data, not code (a lang JSON, a config list), and say so in the name.

## Detection

```bash
python3 $TEST_SLOP/scripts/scan.py . | sed -n '/## reads-source/,/^$/p'
```

Reference: [Pest — Architecture Testing](https://pestphp.com/docs/arch-testing) · [Google Testing Blog — Change-detector tests considered harmful](https://testing.googleblog.com/2015/01/testing-on-toilet-change-detector-tests.html) · Internal: [`brittle-copy-pinned`](brittle-copy-pinned.md), [`brittle-implementation-calls`](brittle-implementation-calls.md)
