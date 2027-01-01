---
title: Turn Form Requests Into Input Structs, and Rename the Rules
impact: HIGH
impactDescription: Avoids rules that do not exist, a missing authorization declaration, and PATCH requests that clear columns
tags: laravel-rust, laravel-php, porting, validation, form-request, input
---

## Turn Form Requests Into Input Structs, and Rename the Rules

**Impact: HIGH (Avoids rules that do not exist, a missing authorization declaration, and PATCH requests that clear columns)**

## In Laravel PHP

```php
class UpdatePostRequest extends FormRequest
{
    public function authorize(): bool
    {
        return $this->user()->can('update', $this->route('post'));
    }

    public function rules(): array
    {
        return [
            'title' => ['sometimes', 'required', 'string', 'max:255'],
            'summary' => ['nullable', 'string', 'max:500'],
            'status' => ['required', 'in:draft,published'],
        ];
    }
}
```

## What Changes

- **A struct, not a class**: `#[laravel::input]` (or `#[laravel::input(fills = Post)]` when it writes a model) with `#[validate(..)]` on each field
- **Authorization is mandatory**: "a handler that validates a type without `anyone`, `authenticated`, or an `authorize` function doesn't compile". `authorize()` becomes `#[validate(authorize(PostPolicy::update, route("post")))]`. When it fails, "a guest gets a `403` rather than a redirect to your login page"
- **Types replace some rules**: `string`, `integer` and `boolean` come from the field type. `nullable` is an `Option<T>` field. `sometimes` is `Sometimes<T>`
- **Rule names differ**:

| Laravel PHP | Laravel for Rust |
|---|---|
| `max:255`, `min:3` (strings) | `max_length(255)`, `min_length(3)` |
| `max`, `min`, `between` (numbers) | `max_value(..)`, `min_value(..)`, `between(..)` |
| `max` (files, kilobytes) | `max_kilobytes(..)` |
| `max`, `min` (arrays) | `max_items(..)`, `min_items(..)` |
| `in:a,b`, `not_in:a,b` | `one_of(["a", "b"])`, `not_one_of([..])`: the choices go in brackets, even a single one |
| `unique:posts,slug`, `exists:categories,id` | `unique(Post::slug)`, `exists(Category::id)` (typed columns) |
| `Rule::unique('users')->ignore($user->id)` | `unique(User::email, ignore = user)` (the signed-in user), or `ignore = route("team")` |
| `'roles' => 'distinct'`, `'invitees.*.email' => 'distinct'` | `distinct` on the list, or `distinct(email)` on a `Vec` of structs (0.6.0): both go on the list field, not on an item |
| `current_password` | `current_password` on a `laravel::hash::Password` field |
| `regex:/^[a-z]+$/` | `regex(r"\A[a-z]+\z")`: no delimiters, matches anywhere unless anchored |
| `mimes:csv` | `extensions("csv")`: "`mimes("csv")` rejects every CSV file". `extensions` checks only the file name, while PHP's `mimes:csv` also inspects the contents; parse and reject bad rows in the handler |

- **`unique` follows the column's collation**: "A MySQL column with a case-insensitive collation finds `Taylor@example.com` when the row has `taylor@example.com`, while PostgreSQL and SQLite compare text exactly." A PHP app on MySQL that relied on that gets different uniqueness on a PostgreSQL text column; decide how the port compares emails before moving the data. Tested on laravel-rust 0.7.0 on PostgreSQL 18: with a row holding `taylor@example.com`, `unique(User::email)` accepted `Taylor@example.com` (`200`) and rejected `taylor@example.com` (`422`)
- **A `rules()` that reads the request** (the route's model, the user) becomes `#[validate(authenticated, rules = Self::rules)]` (or with `anyone` or `authorize(..)`) and an `async fn rules(&self, request: &Request, rules: Rules) -> laravel::Result<Rules>` in the struct's `impl` (0.4.0)
- **Precognition**: PHP's `HandlePrecognitiveRequests` middleware is `.precognitive()` on the route or group (0.4.0). A request with the `Precognition: true` header runs the route's middleware, the authorization and the rules, then stops before the handler: "If the fields pass, Laravel responds with an empty `204 No Content` response; if they fail, it returns a `422` JSON response". Inertia's `useForm` sends these requests itself
- **`prepareForValidation`**: none. Use `#[transform(lowercase)]` on a field, or middleware with `request.transform_input`
- **`messages()`**: chain `.message("..")` on a rule, or set `label = ".."`

## Incorrect

```rust
// ❌ PHP shapes: Option for a PATCH field, and any signed-in user may submit
#[laravel::input]
#[validate(authenticated)]
pub struct UpdatePost {
    #[validate(max_length(255))]
    pub title: Option<String>,
    #[validate(max_length(500))]
    pub summary: Option<String>,
}
```

## Correct

```rust
use laravel::validation::Sometimes;

use crate::models::PostPolicy;

// ✅ The policy decides who may submit; Sometimes keeps untouched fields as they are
#[laravel::input]
#[validate(authorize(PostPolicy::update, route("post")))]
pub struct UpdatePost {
    #[validate(required, max_length(255))]
    pub title: Sometimes<String>,
    #[validate(max_length(500))]
    pub summary: Sometimes<Option<String>>,
    #[validate(required, one_of(["draft", "published"]))]
    pub status: String,
}
```

"An `Option` field can't tell a field the request left out from one it sent empty." A field the request leaves out is `Sometimes::Missing`, and "validation skips all of its rules, `required` included".

## Why

- **The same guarantees as PHP, checked earlier**: Who may submit is decided at compile time, and typed `unique`/`exists` columns cannot name a column that does not exist
- **PATCH safety**: `Sometimes<T>` is the port of `sometimes`; `Option<T>` is the port of `nullable`. Mixing them up clears data (see `data-writes`)

Reference: `<docs>/validation.md` (Adding rules from the request, Live validation with Precognition, Contains and distinct) · `<docs>/requests.md` · Internal: `auth-policies`, `data-writes`, `http-handler-arguments`
