# Laravel + Inertia.js + React

Patterns for building modern monolithic applications with Laravel, Inertia.js, and React.

## Overview

27 rules across 5 categories, written for Inertia v3 (Laravel 11.35+ on PHP 8.2+, or PHP 8.3+ for Laravel 13; React 19+). This skill provides guidance for:
- Page component structure and typing
- Form handling with useForm and the `<Form>` component
- Navigation, partial reloads, deferred props and `useHttp` requests
- Shared data and authentication
- Persistent layouts
- File uploads

## Categories

### 1. Page Components (Critical, 7 rules)
Structure, typing, head, partial reloads and deferred props.

### 2. Forms & Validation (Critical, 9 rules)
useForm, the `<Form>` component, errors, file uploads and form state.

### 3. Navigation (High, 6 rules)
Link component, router, preserve state, history and `useHttp`.

### 4. Shared Data (High, 4 rules)
Authentication, flash messages, routes and global props.

### 5. Layouts (Medium, 1 rule)
Persistent, nested and default layouts, layout props.

## Quick Start

```tsx
// Page component with form
import { useForm } from '@inertiajs/react'

export default function Create() {
  const { data, setData, post, processing, errors } = useForm({
    title: '',
    body: '',
  })

  const handleSubmit = (e) => {
    e.preventDefault()
    post(route('posts.store'))
  }

  return (
    <form onSubmit={handleSubmit}>
      <input
        value={data.title}
        onChange={(e) => setData('title', e.target.value)}
      />
      {errors.title && <span>{errors.title}</span>}
      <button disabled={processing}>Submit</button>
    </form>
  )
}
```

## Usage

This skill triggers automatically when:
- Building Inertia.js pages
- Handling forms with useForm
- Managing shared data
- Implementing layouts

## References

- [Inertia.js Documentation](https://inertiajs.com/)
- [Inertia.js v3 Upgrade Guide](https://inertiajs.com/docs/v3/getting-started/upgrade-guide)
- [Laravel Documentation](https://laravel.com/docs)

---

**Version**: 1.3.1 | **Last Updated**: December 2026
