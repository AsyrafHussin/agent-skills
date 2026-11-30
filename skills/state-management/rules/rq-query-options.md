---
title: queryOptions, mutationOptions and skipToken
impact: HIGH
section: Query Fundamentals
tags: react-query, queryOptions, mutationOptions, skipToken, typescript
---

# queryOptions, mutationOptions and skipToken

**Impact: HIGH (one typed source for each query's key, function and options)**

Define each query once with `queryOptions` and reuse that object in `useQuery`, `useSuspenseQuery`, `prefetchQuery` and `getQueryData`. At runtime the helper returns what you pass in; at type level it ties the `queryKey` to the `queryFn` result, so `queryClient.getQueryData(options.queryKey)` is typed instead of `unknown`. `mutationOptions` (TanStack Query v5.82+) does the same for mutations. To disable a query in a type-safe way, pass `skipToken` as the `queryFn` instead of using a non-null assertion.

## Bad Example

```tsx
// Anti-pattern: key and function repeated in every call site
function useTodo(id: number) {
  return useQuery({ queryKey: ['todo', id], queryFn: () => fetchTodo(id) })
}
function prefetchTodo(id: number) {
  return queryClient.prefetchQuery({ queryKey: ['todos', id], queryFn: () => fetchTodo(id) }) // typo: 'todos'
}

// Anti-pattern: cache reads are untyped
const cached = queryClient.getQueryData(['todo', 1]) // unknown

// Anti-pattern: enabled + non-null assertion to satisfy the types
function useUser(userId: string | undefined) {
  return useQuery({
    queryKey: ['user', userId],
    queryFn: () => fetchUser(userId!), // the ! hides the undefined case
    enabled: !!userId,
  })
}
```

## Good Example

```tsx
import {
  queryOptions,
  mutationOptions,
  skipToken,
  useMutation,
  useQuery,
  useQueryClient,
  useSuspenseQuery,
} from '@tanstack/react-query'

// One definition per query: key, function and shared options together
export function todoOptions(id: number) {
  return queryOptions({
    queryKey: ['todo', id],
    queryFn: () => fetchTodo(id),
    staleTime: 60 * 1000,
  })
}

// Reuse everywhere
function TodoDetail({ id }: { id: number }) {
  const { data } = useQuery(todoOptions(id)) // data: Todo | undefined
  return <h2>{data?.title}</h2>
}

function TodoTitle({ id }: { id: number }) {
  const { data } = useSuspenseQuery(todoOptions(id)) // data: Todo
  return <span>{data.title}</span>
}

await queryClient.prefetchQuery(todoOptions(1))
const cached = queryClient.getQueryData(todoOptions(1).queryKey) // Todo | undefined

// Override per call site; inference follows select
function TodoDone({ id }: { id: number }) {
  const { data: done } = useQuery({ ...todoOptions(id), select: (todo) => todo.done }) // boolean | undefined
  return <input type="checkbox" checked={done ?? false} readOnly />
}

// Type-safe disabling with skipToken: no ! and no separate enabled flag
function useUser(userId: string | undefined) {
  return useQuery({
    queryKey: ['user', userId],
    queryFn: userId ? () => fetchUser(userId) : skipToken,
  })
}

// mutationOptions (v5.82+): share a mutation definition
export const createTodoOptions = mutationOptions({
  mutationKey: ['todo', 'create'],
  mutationFn: (input: { title: string }) => createTodo(input),
})

function NewTodoButton() {
  const queryClient = useQueryClient()
  const createTodoMutation = useMutation({
    ...createTodoOptions,
    onSuccess: (todo) => {
      queryClient.setQueryData(todoOptions(todo.id).queryKey, todo) // checked against Todo
    },
  })
  return (
    <button onClick={() => createTodoMutation.mutate({ title: 'New todo' })}>
      Add
    </button>
  )
}
```

## Why

1. **Single Source of Truth**: The key and the function live together, so a prefetch or invalidation cannot drift to a different key.

2. **Typed Cache Access**: A `queryKey` from `queryOptions` carries the data type, so `getQueryData` and `setQueryData` are checked without manual generics.

3. **Works With Every Hook**: The same object goes to `useQuery`, `useSuspenseQuery`, `useQueries`, `prefetchQuery` and `ensureQueryData`; `infiniteQueryOptions` covers infinite queries.

4. **No Non-Null Assertions**: `skipToken` narrows the parameter inside the `queryFn`, so a missing id is handled by the types instead of hidden by `!`.

When to use this pattern:
- Any query used in more than one place (component, prefetch, cache update)
- Query key factories: return `queryOptions(...)` from the factory instead of a bare key
- Conditional queries in TypeScript code

When NOT to use:
- `skipToken` when you need `refetch()`: calling it on a query that uses `skipToken` throws a `Missing queryFn` error, so use `enabled: false` there
- `skipToken` with `useSuspenseQuery`: suspense queries cannot be disabled; render the component only when the input exists
- Type inference does not reach `getQueriesData` (plural); type that result yourself

Reference: [Query Options](https://tanstack.com/query/v5/docs/framework/react/guides/query-options), [TypeScript: Typing Query Options and skipToken](https://tanstack.com/query/v5/docs/framework/react/typescript), [Disabling Queries](https://tanstack.com/query/v5/docs/framework/react/guides/disabling-queries), [mutationOptions](https://tanstack.com/query/v5/docs/framework/react/reference/mutationOptions)
