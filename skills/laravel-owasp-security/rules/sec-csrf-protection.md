---
title: Enforce CSRF Protection
impact: HIGH
impactDescription: Prevents forged cross-site requests that perform actions on behalf of authenticated users
tags: security, csrf, inertia, webhooks, middleware, owasp-a01
---

## Enforce CSRF Protection

**Impact: HIGH (Prevents forged cross-site requests that perform actions on behalf of authenticated users)**

## Why It Matters

- **Risk**: A malicious website tricks an authenticated user's browser into submitting a state-changing request (payment, delete, password change) to your application without the user's knowledge
- **Impact**: Unauthorized transactions, account deletion, privilege changes
- **OWASP**: A01:2025 — Broken Access Control (CSRF, CWE-352, is mapped there in the Top 10:2025)

## Incorrect

```php
<?php

// ❌ Excluding all POST routes from CSRF — disables protection globally
$middleware->validateCsrfTokens(except: ['*']);
```

```php
<?php

// ❌ Excluding authenticated routes from CSRF without justification
$middleware->validateCsrfTokens(except: [
    '/admin/settings',   // Authenticated — should NOT be excluded
    '/payments/*',       // Authenticated — should NOT be excluded
    '/webhooks/*',       // OK — external webhook callback
]);
```

```tsx
// ❌ Custom fetch bypassing Inertia router without CSRF token
async function deleteAccount() {
    await fetch('/account', {
        method: 'DELETE',
        // Missing X-XSRF-TOKEN header — CSRF protection not sent
    });
}
```

```blade
{{-- ❌ Traditional Blade form without @csrf --}}
<form method="POST" action="/profile">
    <input type="text" name="name">
    <button type="submit">Update</button>
    {{-- Missing @csrf — request will be rejected or vulnerable --}}
</form>
```

**Problems:**
- Excluding authenticated routes from CSRF allows cross-site forged requests
- Custom `fetch` calls bypass Inertia's automatic CSRF header injection
- Inertia v3 no longer ships Axios, so code that relied on Axios reading the cookie may now have no Axios at all, or an Axios the app installed and configured itself
- Blade forms without `@csrf` are either rejected (if protection is on) or vulnerable (if excluded)

## Correct

### Only Exclude Stateless Webhook Routes

```php
<?php

// ✅ Only exclude external webhook callbacks that cannot send CSRF tokens
// bootstrap/app.php
$middleware->validateCsrfTokens(except: [
    '/webhooks/payments',   // Third-party callback — cannot include CSRF token
    '/webhooks/billing',    // Third-party callback — cannot include CSRF token
]);

// All authenticated routes remain CSRF-protected
```

### Inertia Handles CSRF Automatically

Inertia v3 uses its own HTTP client (Axios is no longer shipped). It reads Laravel's `XSRF-TOKEN` cookie and sends it in the `X-XSRF-TOKEN` header on every same-origin request. Laravel's CSRF middleware (`PreventRequestForgery` in Laravel 13; `VerifyCsrfToken` extends it) accepts that header. Keep the `XSRF-TOKEN` cookie in place and do not rename it unless you also set `http.xsrfCookieName` / `http.xsrfHeaderName` in `createInertiaApp`.

```tsx
import { router, useForm, useHttp } from '@inertiajs/react';

// ✅ Inertia router automatically sends X-XSRF-TOKEN header
router.post('/profile', { name: 'Jane' });

// ✅ useForm also handles CSRF automatically
const { data, setData, post } = useForm({ name: '' });
post('/profile');  // X-XSRF-TOKEN sent automatically

// ✅ For JSON calls that are not page visits, use useHttp (same client, same header)
const http = useHttp({});
await http.delete('/account');
```

### Custom fetch Must Include CSRF Token

```tsx
// ✅ If you must use native fetch, read the token from the cookie
function getCsrfToken(): string {
    return document.cookie
        .split('; ')
        .find(row => row.startsWith('XSRF-TOKEN='))
        ?.split('=')[1] ?? '';
}

await fetch('/account', {
    method: 'DELETE',
    headers: {
        'X-XSRF-TOKEN': decodeURIComponent(getCsrfToken()),
        'Content-Type': 'application/json',
    },
});
```

### Always Use @csrf in Blade Forms

```blade
{{-- ✅ @csrf in every POST/PUT/DELETE Blade form --}}
<form method="POST" action="/profile">
    @csrf
    @method('PATCH')
    <input type="text" name="name" value="{{ auth()->user()->name }}">
    <button type="submit">Update Profile</button>
</form>
```

### Verify Webhooks with Signature Instead of CSRF

```php
<?php

declare(strict_types=1);

// ✅ Webhook route excluded from CSRF — so it must prove the caller another way
use App\Models\Order;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

class PaymentWebhookController extends Controller
{
    public function __invoke(Request $request): JsonResponse
    {
        // HMAC over the raw body with a secret shared with the provider
        // (use the provider's documented header and scheme, or its SDK, when it has one)
        $expected = hash_hmac('sha256', $request->getContent(), config('services.payments.webhook_secret'));

        abort_unless(hash_equals($expected, (string) $request->header('X-Signature')), 401);

        $order = Order::where('reference', $request->input('reference'))->firstOrFail();

        // Idempotent: a replayed or duplicate event changes nothing
        if ($request->input('status') === 'succeeded' && $order->status !== 'paid') {
            $order->update(['status' => 'paid']);
        }

        return response()->json(['ok' => true]);
    }
}

// Prefer confirming the payment with the provider's API (amount, currency, order)
// before fulfilling, and reject events older than a few minutes if the provider
// signs a timestamp.
```

## Recommended Patterns

| Pattern | Use Case |
|---------|----------|
| `validateCsrfTokens(except: ['/webhooks/*'])` | Only exclude third-party callbacks |
| Inertia `router.post/put/delete` | All form submissions — CSRF automatic |
| `useForm` hook | Forms with Inertia — CSRF automatic |
| `useHttp` for JSON calls (Inertia v3) | Same client as the router; sends X-XSRF-TOKEN on same-origin requests |
| Native `fetch` | Read `XSRF-TOKEN` cookie and send `X-XSRF-TOKEN` yourself |
| `@csrf` in Blade forms | Non-Inertia forms |
| Webhook signature verification | Authenticate excluded routes differently |

Reference: [Laravel CSRF Protection](https://laravel.com/docs/13.x/csrf) | [Inertia.js CSRF Protection (v3)](https://inertiajs.com/docs/v3/security/csrf-protection) | [OWASP A01:2025](https://top10.owasp.org/2025/A01_2025-Broken_Access_Control/)
