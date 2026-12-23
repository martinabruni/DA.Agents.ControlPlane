---
name: dotnetter
description: >-
  Apply repository conventions when generating or refactoring .NET backend
  application code. Use for C# changes under src/domains, src/businesses,
  src/infrastructures, and src/presentations, including business services,
  integrations, dependency injection, options, validation, mapping, and persistence,
  even when the request does not explicitly mention coding conventions.
---

# Dotnetter

Apply the conventions below to application `.cs` files under:

- `src/domains/`
- `src/businesses/`
- `src/infrastructures/`
- `src/presentations/`

Ignore scripts, tooling, and non-application C# files unless the task explicitly
targets them.

## Working approach

1. Inspect the affected feature, project references, and existing registration
   patterns before editing. Check the configured C# language version before using
   newer syntax.
2. Apply the relevant conventions to the requested changes. Preserve existing
   behavior during refactoring and keep unrelated code outside the change.
3. Check modified code against each applicable convention below and run the
   relevant existing build or tests. Report any unresolved conflicts or validation
   blockers explicitly.

## Architecture

- Keep business logic in the Business layer.
- Create one Infrastructure project per external integration type and name it
  `Client.Project.<IntegrationType>`.
- Keep domain models separate from infrastructure persistence or transport models
  and translate across boundaries with Mapster.

## Files and namespaces

- Keep one type per file.
- Make classes `sealed` by default. Remove `sealed` only when real extensibility
  is required, including a base class that entities derive from.
- Use file-scoped namespaces.
- Organize each project by role-based folders: `Configurations/` for options
  models, `Dtos/` for request/response and other transport models, and
  `Extensions/` for extension classes such as `ServiceCollectionExtensions.cs`.
  Namespaces follow the folder (e.g. `<Project>.Configurations`,
  `<Project>.Dtos`), except DI extensions, which keep
  `Microsoft.Extensions.DependencyInjection`.
- Use collection expressions such as `[]` when the target type and configured
  language version support them.
- Prefer `Count` over `Any()` when both are equivalent.
- Use `is null` and `is not null` instead of `== null` and `!= null`.
- Keep code comments rare. Use XML documentation on interfaces and
  `/// <inheritdoc/>` on implementations.
- Put one parameter per line in long method or constructor signatures.
- Prefer the least code that clearly expresses the implementation.

## Dependency injection and configuration

- In `ServiceCollectionExtensions.cs`, use
  `namespace Microsoft.Extensions.DependencyInjection;`.
- These DI and options rules apply to every layer, including Presentation, which
  exposes `Add<PresentationProjectName>(Action<Options>)` named after its project
  (e.g. `AddApi` for an `Api` project), not a generic `AddPresentation`.
- Expose `AddBusiness(Action<BusinessOptions>)` for the Business layer.
- Expose `Add<Integration>(Action<Config>)` for each integration and compose them
  from `AddInfrastructure(Action<InfrastructureOptions>)`.
- Keep validation inside the options model through `Validate()`. Do not duplicate
  it in DI registration.
- Keep secrets and environment-specific values in configuration, never hardcoded
  in code.

## Validation, mapping, and async

- Validate request and input models with FluentValidation.
- Use Mapster only through `.Adapt<T>()`.
- Register Mapster configuration globally in DI rather than passing mapper
  configuration around per call.
- Propagate `CancellationToken` through async public APIs and downstream calls.

## Domain and persistence

- When the solution models persistent entities in domain, define `IEntity<T>` and
  `BaseEntity<T>` under domain `Common` and derive persistent domain entities from
  that base.
- Keep repositories and adapters aligned with the feature-first structure.
- Use interfaces, factories, and strategies when they clarify the architecture
  rather than adding ceremony.
