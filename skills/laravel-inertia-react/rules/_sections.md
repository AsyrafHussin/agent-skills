# Rule Sections

## Priority Levels

| Level | Description | When to Apply |
|-------|-------------|---------------|
| CRITICAL | Essential for any Inertia app | Always |
| HIGH | Important for maintainability and UX | Most projects |
| MEDIUM | Performance and developer experience | Growing applications |
| LOW | Specialized patterns | Large-scale apps |

## Section Overview

### Page Components (CRITICAL)
Core patterns for building Inertia page components. Proper TypeScript typing, Head management, layout assignment, props handling, partial reloads, and deferred props.

### Forms & Validation (CRITICAL)
Complete form handling with the useForm hook and the `<Form>` component. Validation errors, file uploads, progress tracking, dirty state, and data transformation.

### Navigation (HIGH)
Inertia's Link component and router for SPA-like navigation. Programmatic navigation, state preservation, history management, external links, and `useHttp` for requests that are not page visits.

### Shared Data (HIGH)
Global props shared across all pages via HandleInertiaRequests middleware. Authentication data, flash messages, Ziggy routes (or Wayfinder), and app configuration.

### Layouts (MEDIUM)
Persistent layout patterns that maintain state across navigation. Prevents unnecessary re-renders and provides better performance.
