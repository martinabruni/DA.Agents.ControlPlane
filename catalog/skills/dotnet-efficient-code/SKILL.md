---
name: dotnet-efficient-code
description: Write, review, or refactor C# / .NET 10 code for algorithmic and allocation efficiency. Use whenever the user asks to optimize C# code, reduce complexity (O(n²)→O(n)/O(1)), choose the right collection (List vs HashSet vs Dictionary vs FrozenDictionary), replace ToList/ToArray/LINQ chains, use collection expressions, Span/ReadOnlySpan, SearchValues, stackalloc/ArrayPool, avoid repeated lookups or enumerations, cut allocations/GC pressure, or enable CA18xx performance analyzers. Also use when reviewing a diff or a hot path for performance smells, even if the user does not say "performance" explicitly (e.g. "this loop is slow", "is Contains in a loop ok?", "should I use a HashSet here?").
---

# Efficient C# / .NET 10

Efficiency gains come in this order of impact. Work top-down and stop when the code is fast enough — syntax-level tweaks rarely matter if the algorithm or the I/O is wrong.

1. **Algorithm and data structure** (complexity class).
2. **I/O and round trips** (database, HTTP, files): batch, filter server-side, page, project only needed columns.
3. **Allocations** (GC pressure, copies, boxing).
4. **Micro-optimizations** (only with a measurement).

## Workflow

1. **Locate the cost.** Find loops (`for`, `foreach`, LINQ lambdas) and, inside them, any call that is itself O(n): `List.Contains/IndexOf/Find/FirstOrDefault/Any/Remove`, `Insert/RemoveAt`, `string +=`, `Substring`, `OrderBy`, repeated `Count()`, a query executed per item. Nested O(n) inside O(n) is the usual real problem.
2. **Fix the structure first.** Build a lookup **once, outside the loop** (`HashSet`, `Dictionary`, `ToLookup`), then query it. See [references/data-structures.md](references/data-structures.md) for the complexity table and the O(n²)→O(n) patterns.
3. **Remove redundant work.** One lookup per operation, one enumeration per sequence, no intermediate materialization, pre-sized collections. See the rules below.
4. **Reduce allocations** where the code is hot or runs per item/request: spans, `stackalloc`/`ArrayPool`, static caches. See [references/allocations-and-strings.md](references/allocations-and-strings.md).
5. **Verify.** Build, run the existing tests, and — for performance claims — measure (see [references/analyzers-and-measurement.md](references/analyzers-and-measurement.md)). State clearly what was measured versus what is expected from theory.

When *reviewing* rather than editing, report findings as: location → why it is costly (with the complexity) → suggested fix. Rank by impact; do not bury a real O(n²) under style nits.

## Core rules (with the reason)

- **Membership/lookup in a loop → hash-based structure.** `List<T>.Contains` is O(n); `HashSet<T>.Contains` and `Dictionary` lookups are ~O(1). For N×M work this turns O(N·M) into O(N+M). Always pass an explicit comparer for strings (`StringComparer.Ordinal`/`OrdinalIgnoreCase`); never normalize with `ToLower()` just to compare.
- **Build once, read many → `FrozenSet` / `FrozenDictionary`** (`ToFrozenSet`, `ToFrozenDictionary`) in `static readonly` fields for reference data that never changes. They cost more to build and less to read; only use them with trusted keys and long-lived data. Not for data rebuilt per call.
- **One lookup per operation.** `TryGetValue` instead of `ContainsKey`+indexer; `TryAdd` instead of `ContainsKey`+`Add`; `set.Add(x)` (returns bool) instead of `Contains`+`Add`; `Remove` needs no `ContainsKey`; `CollectionsMarshal.GetValueRefOrAddDefault` for "get or create then update" (don't mutate the dictionary while holding the `ref`). Each avoided lookup is a saved hash + compare.
- **Small N is different.** For roughly ≤10–16 items a linear scan over an array/span can beat hashing, and building a set for a single query costs more than it saves. The hash structure pays off when the set is reused or N is large.
- **Pre-size.** `new List<T>(n)`, `new Dictionary<K,V>(n)`, `new HashSet<T>(n)`, `EnsureCapacity`. Growth reallocates and copies (O(n) each time).
- **Materialize once, and only when needed.** Multiple enumeration of an `IEnumerable<T>` re-runs the query. Intermediate `ToList()/ToArray()` in the middle of a chain is pure waste; materialize at the end or when you enumerate more than once. Prefer `Count`/`Length`/`IsEmpty` to `Count()`/`Any()` when the type has them; use `TryGetNonEnumeratedCount` when you only want a free count.
- **Remove in bulk.** `List.RemoveAll(pred)` is a single O(n) pass; `Remove/RemoveAt` in a loop is O(n²).
- **Prefer the right specialised operation over sort-then-pick.** `MinBy/MaxBy` for extremes, `PriorityQueue` for top-k/scheduling, `BinarySearch` on data sorted once, prefix sums for repeated range queries, `CountBy/AggregateBy` (.NET 9+) instead of `GroupBy(...).Select(g => g.Count())`.

## About collection expressions (`[a, ..b]`)

They make code shorter and let the compiler pick an efficient construction (`[]` may be `Array.Empty<T>()`, span targets may be stack-allocated, spreads of countable sources can size exactly). They do **not** change algorithmic complexity: `[..src]` and `src.ToList()` are both an O(n) copy. Use them because they are idiomatic and avoid intermediate LINQ iterators (`[..a, ..b, x]` instead of `a.Concat(b).Append(x).ToList()`), and use span targets (`ReadOnlySpan<T> x = [1, 2, 3];`) or `static readonly` arrays for constant data. Do not present them as an asymptotic optimization. A collection expression is eager: it materializes every element even when the target is `IEnumerable<T>`.

`with(capacity: n, ...)` arguments in collection expressions are C# 15 (.NET 11 preview); on C# 14/.NET 10 pre-size with a constructor or `EnsureCapacity`.

## What .NET 10 / C# 14 already gives (and its limits)

The JIT stack-allocates non-escaping small arrays, closures/delegates and many enumerators (including `IEnumerable<T>`-typed `List`/`Stack`/`Queue`), devirtualizes array interface calls, and LINQ `Contains` after `Distinct/OrderBy/Reverse/Union/Concat` skips the intermediate work. C# 14 adds implicit conversions between `T[]`, `Span<T>`, `ReadOnlySpan<T>`. These are best-effort and depend on inlining/PGO — they reduce constant factors and never turn an O(n²) algorithm into O(n). Do not leave `list.Contains` in a loop because "the runtime got faster".

## Hot-path allocation checklist

Apply where code runs per item, per request, or in tight loops; skip in cold startup code where clarity wins.

- Slice with `AsSpan`, not `Substring`/range on `string` (`s[a..b]` allocates; `Substring` is O(n) + heap).
- Do lookups with a span key via `GetAlternateLookup<ReadOnlySpan<char>>()` (.NET 9+) instead of creating a substring first.
- Repeated searches for a fixed set of chars/strings → `SearchValues.Create(...)` cached in a `static readonly` field, used with `IndexOfAny/ContainsAny`.
- Repeated regex → `[GeneratedRegex]`; `Regex.IsMatch`/`Count` rather than `Match().Success`/`Matches().Count`.
- Temporary buffers: `stackalloc` for small, fixed, non-attacker-controlled sizes; `ArrayPool<T>.Shared.Rent/Return` for larger ones.
- Input parameters that only read a sequence → `ReadOnlySpan<T>` (or `params ReadOnlySpan<T>`, C# 13) so callers allocate nothing.
- String building in loops → `StringBuilder` (with capacity, `Append(char)`) or `string.Join`/`string.Create`; never `+=` in a loop. Reuse format strings with `CompositeFormat`, log with `LoggerMessage`/source-generated logging, and guard costly log arguments.
- Cache and reuse expensive-to-create objects (`JsonSerializerOptions`, `Regex`, comparers, `HttpClient` via factory).
- Avoid boxing (non-generic interfaces, `object`), give struct dictionary keys `IEquatable<T>` + `GetHashCode`, seal classes that are not inherited, mark non-instance members `static`, use `static` lambdas to avoid closures.
- Use `Try*` APIs for expected failures instead of exceptions for control flow.

## Guardrails

- **Don't optimize without evidence in ambiguous cases.** If the loop runs over 20 items once per request, say so and leave it readable; if data size is unknown, ask or state the assumption.
- **Preserve behavior.** Watch semantic differences when swapping structures: `HashSet`/`Dictionary` iteration order is unspecified (use `OrderedDictionary<,>` or keep a list when order matters); comparer choice changes equality; `FrozenDictionary` is immutable; `Distinct` keeps first occurrence; duplicates collapse in sets.
- **Thread-safety.** Frozen/immutable collections are safe to share; `Dictionary`/`HashSet`/`List` are not (use `ConcurrentDictionary` or lock for concurrent writers).
- **Follow the project's conventions first** (error handling, DI, naming, existing analyzers/`.editorconfig`); an efficiency change must not break the surrounding style or public contracts.
- **Be honest about numbers.** Quote official complexity guarantees as such, label ad-hoc timings as indicative, and say when a claim is an inference.

## Reference files

- [references/data-structures.md](references/data-structures.md) — complexity table, choosing a collection, O(n²)→O(n) patterns, FrozenDictionary/alternate lookup details. Read when choosing or replacing a collection.
- [references/allocations-and-strings.md](references/allocations-and-strings.md) — spans, strings, buffers, LINQ pitfalls, async/struct/closure notes. Read for allocation-focused work.
- [references/analyzers-and-measurement.md](references/analyzers-and-measurement.md) — CA18xx rules to enable, `.editorconfig` snippet, BenchmarkDotNet template, quick sanity-check method. Read when asked to enforce rules or prove a gain.
