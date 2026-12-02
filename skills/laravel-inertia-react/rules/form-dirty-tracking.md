---
section: forms
priority: high
description: Track unsaved changes with isDirty and warn before navigation
keywords: [isDirty, unsaved, changes, navigation, warning, beforeunload]
---

# Form Dirty Tracking

Use Inertia's isDirty flag to track unsaved changes and warn users before navigating away from modified forms.

## Bad Example

```tsx
// Anti-pattern: Not tracking form changes
export default function EditProfile({ user }) {
  const { data, setData, put } = useForm({
    name: user.name,
    email: user.email,
  });

  // Users can navigate away and lose all changes without warning
  return (
    <form onSubmit={(e) => { e.preventDefault(); put('/profile'); }}>
      <input
        value={data.name}
        onChange={(e) => setData('name', e.target.value)}
      />
      <button type="submit">Save</button>
    </form>
  );
}

// Anti-pattern: Manual dirty tracking
const [originalData] = useState({ name: user.name, email: user.email });
const [isDirty, setIsDirty] = useState(false);

useEffect(() => {
  setIsDirty(
    data.name !== originalData.name ||
    data.email !== originalData.email
  );
}, [data]);
```

## Good Example

```tsx
// resources/js/Pages/Profile/Edit.tsx
import { useForm, router } from '@inertiajs/react';
import { FormEventHandler, useEffect, useRef } from 'react';

interface ProfileForm {
  name: string;
  email: string;
  bio: string;
}

interface EditProfileProps {
  user: User;
}

export default function EditProfile({ user }: EditProfileProps) {
  const { data, setData, put, processing, errors, isDirty, reset } = useForm<ProfileForm>({
    name: user.name,
    email: user.email,
    bio: user.bio || '',
  });
  // True only while put() runs: the 'before' event of the form's own save fires
  // synchronously inside that call, so the guard below lets just that visit through
  const submitting = useRef(false);

  // Warn before browser close/refresh
  useEffect(() => {
    const handleBeforeUnload = (e: BeforeUnloadEvent) => {
      if (isDirty) {
        e.preventDefault();
        e.returnValue = '';
      }
    };

    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => window.removeEventListener('beforeunload', handleBeforeUnload);
  }, [isDirty]);

  // Intercept Inertia link and router visits (not browser Back/Forward, which
  // restore history without a 'before' event)
  useEffect(() => {
    const removeListener = router.on('before', (event) => {
      if (submitting.current) return; // the form's own submit fires 'before' too
      if (isDirty && !confirm('You have unsaved changes. Are you sure you want to leave?')) {
        event.preventDefault();
      }
    });

    return () => removeListener();
  }, [isDirty]);

  const submit: FormEventHandler = (e) => {
    e.preventDefault();
    // On success useForm copies the current data into its defaults, so isDirty
    // turns false. The fieldset and Discard are disabled while saving, so that
    // data is exactly what was sent. A link clicked mid-save still asks first
    submitting.current = true;
    try {
      put(route('profile.update'));
    } finally {
      submitting.current = false;
    }
  };

  return (
    <div>
      {/* Unsaved changes indicator */}
      {isDirty && (
        <div className="mb-4 flex items-center justify-between rounded-md bg-amber-50 px-4 py-2 text-amber-800">
          <span>You have unsaved changes</span>
          <button
            type="button"
            onClick={() => reset()}
            disabled={processing}
            className="text-sm underline hover:no-underline"
          >
            Discard changes
          </button>
        </div>
      )}

      <form onSubmit={submit}>
        {/* No edits while the save is in flight */}
        <fieldset disabled={processing} className="space-y-6">
          <div>
            <label htmlFor="name" className="block text-sm font-medium">
              Name
            </label>
            <input
              id="name"
              value={data.name}
              onChange={(e) => setData('name', e.target.value)}
              className="mt-1 block w-full rounded-md border-gray-300"
            />
          </div>

          <div>
            <label htmlFor="email" className="block text-sm font-medium">
              Email
            </label>
            <input
              id="email"
              type="email"
              value={data.email}
              onChange={(e) => setData('email', e.target.value)}
              className="mt-1 block w-full rounded-md border-gray-300"
            />
          </div>

          <div>
            <label htmlFor="bio" className="block text-sm font-medium">
              Bio
            </label>
            <textarea
              id="bio"
              value={data.bio}
              onChange={(e) => setData('bio', e.target.value)}
              rows={4}
              className="mt-1 block w-full rounded-md border-gray-300"
            />
          </div>

          <div className="flex items-center gap-4">
            <button
              type="submit"
              disabled={processing || !isDirty}
              className="rounded-md bg-blue-600 px-4 py-2 text-white disabled:opacity-50"
            >
              {processing ? 'Saving...' : 'Save Changes'}
            </button>

            <span className="text-sm text-gray-500">
              {isDirty ? 'Unsaved changes' : 'All changes saved'}
            </span>
          </div>
        </fieldset>
      </form>
    </div>
  );
}

// Custom hook for reusable dirty tracking with navigation blocking
import { useForm as useInertiaForm, router } from '@inertiajs/react';
import type { FormDataType } from '@inertiajs/core';
import { useEffect, useRef } from 'react';

function useFormWithNavBlock<T extends FormDataType<T>>(initialData: T) {
  const form = useInertiaForm<T>(initialData);
  const submitting = useRef(false);

  // Block browser navigation
  useEffect(() => {
    const handler = (e: BeforeUnloadEvent) => {
      if (form.isDirty) {
        e.preventDefault();
        e.returnValue = '';
      }
    };
    window.addEventListener('beforeunload', handler);
    return () => window.removeEventListener('beforeunload', handler);
  }, [form.isDirty]);

  // Block Inertia navigation, except this form's own save
  useEffect(() => {
    return router.on('before', (event) => {
      if (form.isDirty && !submitting.current) {
        if (!confirm('Discard unsaved changes?')) {
          event.preventDefault();
        }
      }
    });
  }, [form.isDirty]);

  // Submit through save() so the guard lets the form's own request through.
  // The flag is set only for the synchronous call that fires its 'before' event,
  // so other visits during the save are still guarded, and an onBefore that
  // returns false cannot leave it set
  type Options = NonNullable<Parameters<typeof form.post>[1]>;
  const save = (method: 'post' | 'put' | 'patch', url: string, options: Options = {}) => {
    submitting.current = true;
    try {
      form[method](url, options);
    } finally {
      submitting.current = false;
    }
  };

  return { ...form, save };
}

// Usage
function MyForm({ initialData }) {
  const { data, setData, save, processing, isDirty } = useFormWithNavBlock({
    title: initialData.title,
    content: initialData.content,
  });

  // Link and router visits are guarded; browser Back/Forward are not
  return (
    <form onSubmit={(e) => { e.preventDefault(); save('put', `/posts/${initialData.id}`); }}>
      <fieldset disabled={processing}>{/* ... */}</fieldset>
    </form>
  );
}
```

## Why

Dirty tracking prevents accidental data loss:

1. **User Protection**: Warn users before they lose unsaved work
2. **Built-in Support**: isDirty is provided by useForm automatically
3. **Browser Events**: `beforeunload` covers refresh, closing the tab and leaving the site
4. **Inertia Navigation**: `router.on('before')` intercepts `<Link>` and `router` visits, including the form's own submit. That event fires synchronously inside `put()`, so a flag set only around the call lets that one visit through and keeps guarding links clicked while the save runs. Browser Back and Forward between Inertia pages fire no `before` event and are not blocked
5. **Visual Feedback**: Show users when they have unsaved changes
6. **Button States**: Disable submit button when no changes exist
7. **Better UX**: Users trust the form won't lose their data
