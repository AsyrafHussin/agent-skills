---
section: forms
priority: high
description: Use the Form component for simple forms that submit named inputs without useForm state
keywords: [form, component, uncontrolled, name, submit, errors, processing, reset]
---

# Form Component

Inertia's `<Form>` component submits like a plain HTML form but through Inertia, so the page does not fully reload. Inputs only need a `name` (and a `defaultValue` when editing). Reach for it when a form needs no per-keystroke state; use `useForm` when you need to read or change values while the user types.

## Bad Example

```tsx
// Anti-pattern: a native form posts a full page reload and loses Inertia state
export default function Create() {
  return (
    <form action="/users" method="post">
      <input type="text" name="name" />
      <button type="submit">Create User</button>
    </form>
  );
}

// Anti-pattern: useForm plus onChange on every field for a form that never reads its values
const { data, setData, post } = useForm({ name: '', email: '' });
// ...
<input value={data.name} onChange={(e) => setData('name', e.target.value)} />
```

## Good Example

```tsx
// resources/js/Pages/Users/Create.tsx
import { Form } from '@inertiajs/react';

export default function Create() {
  return (
    <Form
      action="/users"
      method="post"
      resetOnSuccess
      disableWhileProcessing
      options={{ preserveScroll: true }}
      className="space-y-4 inert:opacity-50"
    >
      {({ errors, processing, wasSuccessful }) => (
        <>
          <div>
            <label htmlFor="name">Name</label>
            <input id="name" type="text" name="name" />
            {errors.name && <p className="text-sm text-red-600">{errors.name}</p>}
          </div>

          <div>
            <label htmlFor="email">Email</label>
            <input id="email" type="email" name="email" />
            {errors.email && <p className="text-sm text-red-600">{errors.email}</p>}
          </div>

          {/* Give checkboxes an explicit value; without one a checked box submits "on" */}
          <label>
            <input type="checkbox" name="subscribe" value="1" /> Subscribe
          </label>

          <button type="submit" disabled={processing}>
            {processing ? 'Creating...' : 'Create User'}
          </button>

          {wasSuccessful && <p>User created.</p>}
        </>
      )}
    </Form>
  );
}
```

```tsx
// Editing: set starting values with defaultValue / defaultChecked
<Form action={`/users/${user.id}`} method="put">
  <input type="text" name="name" defaultValue={user.name} />
  <input type="text" name="address[city]" defaultValue={user.address.city} />
  <button type="submit">Save</button>
</Form>
```

Top-level props (`transform`, `headers`, `errorBag`, `showProgress`) shape the submission itself. Visit options such as `preserveScroll`, `only` and `reset` go inside `options`, because they control the visit that follows.

## Why

1. **Less Code**: No state per field; named inputs, nested names (`address[city]`) and file inputs are collected for you
2. **Same Server Contract**: Laravel validation errors arrive in the `errors` slot prop, keyed with dotted names for nested fields
3. **Built-in States**: `processing`, `progress`, `wasSuccessful`, `isDirty`, `reset` and `cancel` come from the slot
4. **Safe Double Submit**: `disableWhileProcessing` puts the `inert` attribute on the form while it submits
5. **Right Tool**: Keep `useForm` for forms whose values drive other UI while typing

Reference: [Forms: Form Component (v3)](https://inertiajs.com/docs/v3/the-basics/forms)
