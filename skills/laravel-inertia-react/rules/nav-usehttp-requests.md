---
section: navigation
priority: high
description: Use useHttp for JSON requests that should not trigger an Inertia page visit
keywords: [usehttp, http, json, api, fetch, axios, request, csrf, search]
---

# useHttp for Non-Visit Requests

Not every request should be a page visit. For JSON endpoints (search suggestions, a "check availability" call, an upload to an API route) use `useHttp`. It has the same state as `useForm` (`processing`, `errors`, `progress`) but makes a plain HTTP request and returns the parsed JSON, without touching the page or history.

Inertia v3 no longer ships Axios, so do not assume `axios` is installed for these calls.

## Bad Example

```tsx
// Anti-pattern: a page visit just to fetch suggestions
router.get('/products', { q }, { preserveState: true }); // re-renders the page, adds history

// Anti-pattern: v2 habit; Inertia v3 does not install Axios for you
import axios from 'axios';
const { data } = await axios.get('/api/products/suggest', { params: { q } });

// Anti-pattern: bare fetch with hand-rolled loading, errors and CSRF
const [loading, setLoading] = useState(false);
const res = await fetch('/api/products', { method: 'POST', body: JSON.stringify(form) });
```

## Good Example

```tsx
// resources/js/Components/ProductSuggest.tsx
import { useHttp } from '@inertiajs/react';
import { useRef, useState } from 'react';

interface Suggestion {
  id: number;
  name: string;
}

export default function ProductSuggest() {
  const { data, setData, get } = useHttp<{ q: string }, Suggestion[]>({ q: '' });
  // A new request does not abort the previous one, and the hook's `response`,
  // `processing` and `cancel()` track one request at a time. Overlapping requests
  // can finish in any order, so keep the list and loading state here and accept
  // only the latest request's result
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
  const [searching, setSearching] = useState(false);
  const latest = useRef(0);

  async function search(value: string) {
    setData('q', value);
    const id = ++latest.current;
    setSearching(true);
    try {
      const result = await get('/api/products/suggest');
      if (id === latest.current && result) setSuggestions(result);
    } catch {
      // failed: keep the last list
    } finally {
      if (id === latest.current) setSearching(false);
    }
  }

  return (
    <div>
      <input value={data.q} onChange={(e) => search(e.target.value)} />
      {searching && <p>Searching...</p>}
      <ul>
        {suggestions.map((item) => (
          <li key={item.id}>{item.name}</li>
        ))}
      </ul>
    </div>
  );
}
```

```tsx
// Validation errors from a 422 land in `errors`, like useForm
import { useHttp } from '@inertiajs/react';

export default function QuickAdd() {
  const { data, setData, post, errors, processing } = useHttp({ name: '' });

  async function save(e: React.FormEvent) {
    e.preventDefault();
    try {
      const created = await post('/api/tags', {
        onHttpException: (response) => console.error(response.status), // non-422 errors
        onNetworkError: (error) => console.error(error.message),
      });
      // A 422 resolves with undefined and fills `errors`; only a success returns the parsed body
      if (created) {
        // use the created tag
      }
    } catch {
      // non-422 HTTP errors and network errors also reject after their callback runs
    }
  }

  return (
    <form onSubmit={save}>
      <input value={data.name} onChange={(e) => setData('name', e.target.value)} />
      {errors.name && <p>{errors.name}</p>}
      <button type="submit" disabled={processing}>Add</button>
    </form>
  );
}
```

### Laravel Backend

```php
// routes/web.php: keep it in the web group so the session and CSRF apply
Route::get('/api/products/suggest', [ProductSuggestController::class, '__invoke'])
    ->middleware('auth');

// app/Http/Controllers/ProductSuggestController.php
public function __invoke(Request $request): JsonResponse
{
    $q = (string) $request->string('q');

    return response()->json(
        Product::query()
            ->where('name', 'like', "%{$q}%")
            ->limit(10)
            ->get(['id', 'name'])
    );
}
```

## Why

1. **Right Tool**: Router visits are for pages; `useHttp` is for data that does not change the URL or page
2. **Same API as useForm**: `data`, `setData`, `errors`, `processing`, `progress`, `reset`, `cancel`
3. **CSRF Included**: Inertia's HTTP client reads the `XSRF-TOKEN` cookie and sends it as `X-XSRF-TOKEN` on same-origin requests
4. **No Extra Dependency**: Works without Axios, which Inertia v3 no longer ships
5. **Typed**: `useHttp<TForm, TResponse>` types both the request data and the response
6. **Separate State**: Create one `useHttp` per independent request so their `processing` and `errors` do not collide

Reference: [HTTP Requests (v3)](https://inertiajs.com/docs/v3/the-basics/http-requests) | [CSRF Protection (v3)](https://inertiajs.com/docs/v3/security/csrf-protection)
