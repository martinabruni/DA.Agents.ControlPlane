---
name: frontend-architecture
description: "Apply frontend architecture conventions when creating a web app or adding or refactoring React/TypeScript features, pages, API services, response models, server-state hooks, global error handling, localization, or themes. Use for requests such as 'crea un'app', 'aggiungi una pagina', or 'collega il frontend al backend', even when architecture is not explicitly mentioned. Establish Axios + typed services + TanStack Query, JSON translations, CSS-variable themes, and vendor-independent UI wrappers. Complement visual-design skills; do not replace them."
---

# Frontend architecture

Build a working vertical slice with explicit boundaries:

`page -> feature query hook -> service -> Axios client -> server`

Treat this as an application architecture convention, not a template tied to one domain. Adapt feature names, endpoints, language, and configuration to the application. For a new frontend use React and TypeScript unless the user selects another stack. Preserve an existing stack and ask before a framework migration.

## 1. Inspect the application and contracts

Read repository instructions, frontend entry points, dependency manifests, configuration precedence, existing UI adapters, and relevant backend endpoints and DTOs or OpenAPI schemas.

Before implementing an endpoint, establish its route, HTTP method, request and response shapes, JSON naming policy, optionality, nullability, error contract, and authentication requirements. The server's wire contract is the source of truth, not a guessed UI shape.

When the contract is unavailable, ask for it or explicitly agree on a provisional contract. Do not disguise a missing contract with `any`, `unknown`, or an invented success response.

Keep changes scoped to the requested feature. Reuse existing compatible infrastructure instead of creating a second Axios client, query client, theme provider, or translation setup.

## 2. Organize by responsibility

Use this structure relative to the frontend's own root, including when it is nested in a monorepo:

```text
src/
  api/
    axiosClient.ts
    queryClient.ts
    models/
      <resource>Response.ts
      <resource>Request.ts
    services/
      <resource>Service.ts
  i18n/
    config.ts
    locales/
      it.json
  theme/
    themeProvider.tsx
  components/
    ui/
      Button.tsx
      Card.tsx
  features/
    <resource>/
      <Resource>Page.tsx
      use<Resource>.ts
```

Name features after their actual business responsibility. Put status functionality in `features/status`, for example, rather than an unrelated `features/user`. Add only models and files that the feature needs.

### Contracts and services

- Declare exported response models in `api/models/`; declare request models there when a request has a body or structured input.
- Derive frontend models from the actual serialized backend DTOs. Honor camelCase or other configured JSON names, nullable fields, omitted fields, collection envelopes, enum serialization, and date representations. JSON dates are strings unless an explicit mapping converts them.
- Every service operation declares its concrete return type and uses the matching Axios generic, such as `Promise<ProductResponse>` and `axiosClient.get<ProductResponse>(...)`. Use `void` for an endpoint that genuinely has no response body.
- Use `api/services/` for pure, React-independent HTTP operations. Return the response data rather than Axios transport objects. Forward `AbortSignal` and let errors propagate.
- Keep translations, UI state, notifications, query caching, and React hooks outside services. Services import the shared client and contract models; pages do not call Axios or fetch directly.
- Do not use `unknown` or `any` as service payload models or bypass contracts with double casts. `unknown` remains appropriate for caught exceptions and untrusted error boundaries.
- TypeScript generics describe a contract; they do not validate runtime JSON. Preserve existing runtime validation where present, using the declared model or an established schema, and surface malformed responses explicitly. Add schema tooling only when needed.
- Reuse an existing contract-generation pipeline when available. Otherwise write the needed models from inspected contracts; do not claim handwritten models are automatically synchronized with the backend.

## 3. Configure transport and global errors

Create one Axios instance in `api/axiosClient.ts`, with an externally configurable `baseURL`, a finite timeout, and shared headers. For an unconfigured example, use an explicitly labeled placeholder URL. For a real application, preserve its working deployment configuration instead of replacing it with a dummy endpoint.

Keep the URL browser-reachable. A locally served frontend can call a containerized backend through its published host port, not a Docker service hostname. Preserve CORS requirements for the actual frontend origin.

Make runtime configuration, environment configuration, and local defaults have a documented, deliberate precedence. Do not introduce a fixed runtime config that silently masks a local environment override. Keep secrets out of browser-exposed variables.

Install a response interceptor for blocking/session errors: **401, 403, 500, 503**. Wire these errors to a concrete app-wide handler for localized notification or existing session handling; an unused callback registry alone is incomplete. Do not invent a login flow or destructive session behavior.

Preserve the original Axios error and finish the rejection path with `Promise.reject(error)`. Ensure notification failures do not replace the original request error. Centralize message mapping so global and feature-level handling remain consistent.

Because 503 is also transient, coordinate notifications with query retries: avoid emitting repeated global alerts on every attempt. A final-failure query-cache handler may defer or deduplicate notification, while the interceptor still classifies and propagates the error.

## 4. Configure server state and retry

Create a single application QueryClient in `api/queryClient.ts` and mount its provider at the application boundary. A factory can provide isolated clients for tests; keep the running app's client stable across renders.

Define a central configurable maximum of **3 retries after the initial request**. In TanStack Query's retry callback, allow retries only while `failureCount < MAX_RETRIES`.

Classify Axios errors by response status:

| Error | Retry |
| --- | --- |
| 401, 403, 404 | Stop immediately |
| 408, 502, 503, 504 | Retry within the configured limit |
| Network failure or transport timeout | Retry within the configured limit |
| Cancellation | Stop immediately |
| 500, other non-transient statuses, validation errors, programming/configuration errors | Stop |

Distinguish genuine network failures from Axios configuration errors; absence of a response alone does not make every Axios error transient. Use bounded backoff, and leave mutation retries disabled unless an explicit idempotency strategy makes replay safe.

Implement feature hooks with stable, parameter-aware query keys and service calls that receive TanStack Query's abort signal. Use mutation hooks and targeted invalidation for writes. Keep cache state in TanStack Query rather than duplicating it with effect-driven fetches.

## 5. Localize and theme

Initialize i18next and its React integration once, with JSON resources under `i18n/locales/`. Use the application's chosen default language and a deliberate fallback.

Put all user-visible text in translation resources: headings, loading/empty/error states, buttons, labels, validation messages, accessibility labels, and notification text. Use semantic keys and interpolation, not concatenated sentences. Raw server data is not automatically UI copy; map known status/enum labels when they are displayed as localized labels.

Keep internal diagnostic strings separate from translated user messages. Do not display raw exception messages or untranslated server errors as the UI error strategy. Keep document language synchronized with the active locale.

Implement `theme/themeProvider.tsx` using semantic CSS variables such as `--background`, `--text`, and `--primary`. Ship **Light as the default and only initial theme**, with one centralized token set and a type-safe extension point for Dark. Components consume variables rather than hard-coded colors; a future theme change should require no page edits.

## 6. Isolate the UI vendor

Put application-owned, design-system-agnostic adapters in `components/ui/`. When using Radix or shadcn, contain their imports and vendor-specific composition inside these adapters.

Business pages import UI controls exclusively through local wrappers, not Radix/shadcn packages, generated vendor components, or vendor-specific prop types. Semantic HTML and React remain available for page composition.

Expose application-level props and accessible semantics. Keep business logic and API access out of wrappers. The replacement boundary is `components/ui/`: changing the vendor should not require modifying feature pages.

Preserve keyboard interaction, focus visibility, loading/disabled behavior, label associations, and alert semantics. Add adapters that the feature uses, not a speculative component catalog.

## 7. Complete the vertical slice

Wire Axios, services, models, hooks, localization, theme, and providers into the actual entry point. Cover loading, empty, success, failure, and refetch states as applicable; account for cached data alongside background errors.

Update affected imports, tests, and directly related documentation. Run the smallest existing typecheck, test, and build commands covering the changes.

Verify concrete response/request types, retry eligibility and exhaustion, cancellation, propagation of original errors, global notification behavior, translated UI states, and the UI vendor boundary. Use isolated test QueryClients and deterministic retry delays.

Report what changed and any unverified or provisional contract/configuration assumptions. Deliver integrated code rather than disconnected example snippets.
