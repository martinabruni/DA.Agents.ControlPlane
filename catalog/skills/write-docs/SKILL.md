---
name: write-docs
description: Write and maintain project documentation using the Diataxis framework adapted to plain Markdown (tutorials / how-to / reference / explanation under docs/). Use this skill whenever the user asks to write docs, add a documentation page, create or update a README, document a feature or API, decide where a piece of documentation belongs, or keep docs in sync with code changes — even if they just say "document this" or "the docs are stale". Also use it when an implementation change you are making alters behavior, configuration, endpoints, or workflows that existing docs describe.
---

# Diataxis documentation (Markdown)

Documentation earns trust by being findable and correct. This skill enforces both: every page lives in exactly one quadrant so readers know what to expect from it, and every claim is traced to the code so pages don't rot into fiction.

## The four quadrants

Docs live under `docs/` in plain Markdown (GitHub-flavored; use mermaid fenced blocks for diagrams — GitHub renders them natively):

| Quadrant | Directory | Reader's question | Orientation |
| --- | --- | --- | --- |
| Tutorials | `docs/tutorials/` | "Teach me by doing" | Learning |
| How-to guides | `docs/how-to/` | "How do I do X?" | Task |
| Reference | `docs/reference/` | "What's the exact value/shape?" | Information |
| Explanation | `docs/explanation/` | "Why is it like this?" | Understanding |

Decision tree for placing content:

```
Is it about DOING something?
├── YES: is the reader LEARNING or ACCOMPLISHING?
│   ├── LEARNING → tutorial
│   └── ACCOMPLISHING → how-to
└── NO: is it FACTS or UNDERSTANDING?
    ├── FACTS → reference
    └── UNDERSTANDING → explanation
```

A page that tries to do two jobs does neither well. Split it and cross-link instead.

## Per-quadrant rules

**Tutorials** — step-by-step, one clear path, exact commands, show what the reader should SEE at each step. Never offer choices mid-path (note the alternative exists, take the happy path). Write "we will...". Test every command yourself or mark the page untested.

**How-to guides** — start with the goal ("To switch the backend, ..."), numbered steps, prerequisites up front, end with how to verify it worked. No concept teaching — link to the explanation page instead.

**Reference** — austere, neutral, complete. Tables for parameters/options/env vars/endpoints: name, type, default, purpose. Document ALL options, not the common ones. No opinions, no tutorials.

**Explanation** — discursive: design decisions, alternatives considered, trade-offs, connections to broader concepts. This is where mermaid diagrams of architecture and flows belong.

## Ground every claim in the code

The failure mode of docs is plausible-sounding drift. Before writing any factual claim (a default value, an endpoint method, a flag name, a port), read the source that owns it:

- Configuration defaults → the settings/config module, not memory or tickets (tickets go stale; e.g. a map once recorded a model default that the code had since moved past).
- HTTP endpoints → the route registration code or the installed package source, including the HTTP method (a POST-only endpoint documented as GET is a real bug a reviewer caught).
- Commands and scripts → the package manifest / task runner config.
- Domain vocabulary → the project's glossary (e.g. `CONTEXT.md`). Use its terms exactly; never introduce synonyms.

If you cannot verify a claim, drop it or flag it explicitly as unverified. Reference pages especially: document only what exists.

## Cross-link, don't duplicate

ADR folders, glossaries, and agent conventions already exist in mature repos. Link to them; do not restate their content. Restating creates two sources of truth that diverge silently. Each page ends with a short "See also" section pointing across quadrants and at the canonical sources.

## Filenames and structure

- `lowercase-hyphen.md`: `switch-model-backend.md`, not `howto2.md`.
- `docs/README.md` is the docs home: one line per quadrant, a link to every page, links to ADRs and glossaries.
- When adding a page: pick the quadrant via the decision tree, create the file, add it to `docs/README.md`, and add cross-references from related pages.

## Verify before finishing

1. **Link check** — programmatically resolve every relative Markdown link in the pages you touched (a small shell loop is fine). Broken links are the first thing readers hit.
2. **Fresh-eyes read** — re-read each page as its target reader. Common catches: hardcoded local paths in a from-clone tutorial, commands that only work on the author's machine, claims the code doesn't support.
3. **Quadrant discipline** — confirm no page mixes quadrants (a how-to that teaches concepts, a reference page with opinions).

## Keeping docs in sync

When an implementation change alters behavior, configuration, endpoints, or workflows, update the affected docs in the same commit or PR. Check which quadrant pages describe the thing you changed; `docs/README.md` is the map. New hard-to-reverse decisions belong in an ADR, not in explanation pages — link the ADR from the explanation page instead.