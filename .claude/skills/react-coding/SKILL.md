---
name: react-coding
description: Apply when writing or editing React (.tsx/.jsx) files. Behavioral corrections for hooks, state management, component structure, memoization, security, and common antipatterns.
---

# React Coding

Project conventions override these defaults. Read 2-3 nearby components, `package.json` (React version, compiler), `tsconfig.json`, and the framework config (Next.js, React Router, Remix, Vite) before writing.

## Never rules

- **Never use `useEffect` for derived state.** Compute the value during render; effect plus `setState` adds a render cycle. This is the most common React mistake.

```tsx
// Wrong
const [fullName, setFullName] = useState("");
useEffect(() => setFullName(`${first} ${last}`), [first, last]);

// Correct
const fullName = `${first} ${last}`;
```

- **Never mutate state.** React compares by reference. Use spread, `structuredClone`, or non-mutating methods such as `.toSorted()` (not `.sort()`).
- **Never use an array index as `key` in dynamic lists.** Reordering or removal reuses DOM nodes and corrupts component state. Use stable IDs.
- **Never add `"use client"` by default.** In the Next.js App Router, components are Server Components unless marked. Add it only for hooks, event handlers, or browser APIs, and place the boundary as low in the tree as possible.
- **Never use `forwardRef` in React 19+ code.** `ref` is a regular prop. React 18 still requires `forwardRef`.
- **Never define a component inside another component.** It gets a new identity every render and loses all state.
- **Never suppress `react-hooks/exhaustive-deps`.** It hides stale closures. Fix the code: extract functions, use updater functions, or move objects inside the effect. In React 19.2+, use `useEffectEvent` only for an event fired by an effect that needs the latest value without re-synchronizing.
- **Never mirror props in state.** `useState(prop)` ignores later prop changes. Use the prop directly, or name it `initialX` to signal intent.
- **Never generate class components.** The exception is error boundaries (or use `react-error-boundary`).
- **Never use `dangerouslySetInnerHTML` without sanitizing** (DOMPurify or similar).
- **Never render `React.lazy` components without `<Suspense>`** and an error boundary.

## Effects

Before writing `useEffect`, walk this list:

1. Can the value be computed from props or state? Compute it during render.
2. Is it a response to a user event? Put it in the event handler, not in an effect keyed to a state flag.
3. Does state need to reset when a prop changes? Use `key` on the component (`<Profile key={userId} />`), not an effect.
4. Is it synchronization with an external system (DOM, network subscription, third-party widget)? That is a valid effect; return cleanup.
5. Is it data fetching? Prefer framework data fetching or TanStack Query. In a raw effect, abort on cleanup, check `response.ok`, validate untrusted JSON at the boundary, and capture errors in state (a rethrow inside `.catch` becomes an unhandled rejection).

```tsx
useEffect(() => {
  const controller = new AbortController();
  fetch(`/api/users/${userId}`, { signal: controller.signal })
    .then(r => {
      if (!r.ok) throw new Error(`Request failed: ${r.status}`);
      return r.json();
    })
    .then(data => setUser(userSchema.parse(data)))
    .catch(e => { if (e.name !== "AbortError") setError(e); });
  return () => controller.abort();
}, [userId]);
```

Chained effects that set state for other effects cause render waterfalls (one extra render per link). Compute inline or batch in the event handler.

## Memoization

With React Compiler enabled, start without manual memoization. Keep existing memoization unless you verify that removing it preserves behavior. Check `react-hooks/incompatible-library` warnings. The compiler can skip components that call APIs such as React Hook Form's `watch()` or TanStack Table v8's `useReactTable`. Subscribe to form values with `useWatch` where possible.

Without the compiler, memoize only at measured bottlenecks. When passing props to a memoized child, hoist static objects out of the component: `style={{ color: "red" }}` creates a new reference every render and defeats `React.memo`.

## Hooks

- Call hooks only at the top level of components and custom hooks: never in conditions, loops, nested functions, `try`/`catch`, or after early returns.
- React 19's `use()` can run in conditions and loops, but keep it outside `try`/`catch`. In a Server Component, prefer `await`. In a Client Component, pass a stable promise to `use(promise)` under `<Suspense>` and an error boundary. An uncached promise created during client render can repeat the request on each retry.

## React 19 APIs

- Ref callbacks can return a cleanup function: `ref={(node) => { attach(node); return () => detach(node); }}`.
- `<ThemeContext value="dark">` replaces `<ThemeContext.Provider>`.
- `<Activity mode="hidden">` (React 19.2+) hides UI while keeping its state and cleaning up its effects.
- `<ViewTransition>` (React 19.3+) animates changes made in a Transition. A `<Fragment>` ref in React 19.3+ can reach its child DOM nodes without a wrapper element.
- For a browser-only component in React 19.3+, call `use(browser())` under `<Suspense>`. Import `browser` from `react-dom`. The server renders the fallback and the client renders the component.
- Forms: pass an async function to `<form action={fn}>`; use `useActionState` for state and pending, `useFormStatus` in descendants, and `useOptimistic` for optimistic UI. Do not hand-roll `isSubmitting` state.

```tsx
const [error, submitAction, isPending] = useActionState(
  async (_: unknown, formData: FormData) => {
    const name = formData.get("name");
    if (typeof name !== "string" || name === "") return "Name is required";
    const result = await updateName(name);
    return result.error ?? null;
  },
  null,
);
```

## Component typing

Use plain function declarations with an explicit props interface, not `React.FC`. Model impossible prop combinations with discriminated unions (`{ variant: "link"; href: string; onClick?: never } | { variant: "button"; onClick: () => void; href?: never }`).
