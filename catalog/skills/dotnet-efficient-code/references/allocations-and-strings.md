# Allocations, spans, strings, LINQ (.NET 10 / C# 14)

Contents: collection expressions · spans · strings · buffers · LINQ · types & async · what the JIT already does

## Collection expressions

- Targets: arrays, `Span<T>`/`ReadOnlySpan<T>`, `List<T>` and other collection-initializer types, `IEnumerable<T>`/`IReadOnlyList<T>`/`ICollection<T>`/`IList<T>`, `ImmutableArray<T>` and other `[CollectionBuilder]` types.
- The compiler may size exactly when spread sources are countable, may use `Array.Empty<T>()` for `[]`, and may stack-allocate for span targets. These are compiler choices, not guarantees.
- Eager, not lazy: never use them to represent a large or infinite sequence.
- Good uses: constants (`ReadOnlySpan<int> primes = [2, 3, 5];`), merging (`[..a, ..b, x]`), copying (`List<T> l = [..src];`), empty (`[]`).
- Not an asymptotic optimization: `[..src]` ≈ `src.ToList()` (both O(n)).

## Spans

- Accept `ReadOnlySpan<T>` (or `params ReadOnlySpan<T>`, C# 13) for read-only input. C# 14 converts implicitly between `T[]`, `Span<T>`, `ReadOnlySpan<T>` and lets spans be extension receivers, so call sites need fewer `.AsSpan()`.
- `string` slicing: use `s.AsSpan(start, len)`. Beware `string s2 = s[a..b]` (allocates) and assigning a range of a string/array to a span variable may pick the copying path — write `AsSpan` explicitly.
- Span-based parsing: `int.Parse(ReadOnlySpan<char>)`, `TryParse`, `MemoryExtensions.Split/EnumerateSplits`, `Span.IndexOf/Contains/SequenceEqual/StartsWith` (vectorized).
- Span cannot cross `await`/`yield` or be stored in a field of a normal class; use `Memory<T>` there.

## Strings

- Concatenate in loops with `StringBuilder` (give capacity; use `Append(char)` and typed overloads), `string.Join`, `string.Create`, or interpolated-string handlers; never `+=` repeatedly.
- Compare with `StringComparison.Ordinal[IgnoreCase]` or a comparer, not `ToLower()/ToUpper()`. `StartsWith` instead of `IndexOf == 0`. Char overloads for single characters. `string.IsNullOrEmpty`/`Length == 0` instead of `== ""`.
- Fixed set of separators/needles searched repeatedly → `static readonly SearchValues<char>` (or `SearchValues<string>` with a `StringComparison`), then `span.IndexOfAny(searchValues)`.
- Regex: `[GeneratedRegex(...)]` partial method; untrusted patterns are dangerous — never build patterns from user input without `Regex.Escape`; consider timeouts/`NonBacktracking`.
- Formatting: `CompositeFormat` for repeated `string.Format`, `Convert.ToHexString` instead of `BitConverter.ToString(...).Replace("-", "")`.

## Buffers

- `Span<byte> buf = stackalloc byte[n];` only for small `n` (rule of thumb ≤ ~1 KB) that is not controlled by external input; otherwise `ArrayPool<T>.Shared.Rent(n)` and `Return` in `finally` (rented arrays can be larger than requested; use the requested length, not `array.Length`; clear sensitive data with `clearArray: true`).
- Streams: prefer `Memory<byte>`/`ReadOnlyMemory<byte>` overloads of `ReadAsync/WriteAsync`.

## LINQ

- Enumerate once; materialize only where a sequence is enumerated more than once or must be snapshotted. Return `IReadOnlyList<T>`/`IReadOnlyCollection<T>` when the data is already in memory so callers see the cost and can use `Count`.
- Use `Count`/`Length`/`IsEmpty` instead of `Count()`/`Any()` for collections that have them.
- Hot loops: a plain `for`/`foreach` over `T[]`/`List<T>` has less overhead than a LINQ pipeline (delegates, iterators). Use LINQ for clarity elsewhere; .NET 10 narrowed but did not close the gap.
- `foreach` over the concrete type (`List<T>`, `T[]`) uses a struct enumerator; over `IEnumerable<T>` it allocates unless the JIT proves otherwise. Prefer concrete types for private/local variables.
- Useful .NET 9/10 operators: `CountBy`, `AggregateBy`, `Index`, `LeftJoin`/`RightJoin` (.NET 10), `TryGetNonEnumeratedCount`, `MinBy/MaxBy`.
- Native AOT uses size-optimized LINQ by default; set `<UseSizeOptimizedLinq>false</UseSizeOptimizedLinq>` to get the speed-optimized paths if that matters.

## Types, closures, async

- Small immutable data → `readonly struct`/`record struct`; large structs → pass with `in`/`ref readonly`. Implement `IEquatable<T>` on structs used as keys.
- `sealed` for classes not meant for inheritance; `static` for members not using instance state; initialize statics inline (avoid static constructors).
- Closures allocate a display class: use `static` lambdas and pass state explicitly (`GetOrAdd(key, static (k, arg) => …, arg)`).
- Async: avoid `Task.Run` for I/O; `ValueTask` only when the sync path dominates; use the async API inside async methods; avoid `Task.WhenAll` with a single task.
- Exceptions are slow for control flow: use `TryParse`, `TryGetValue`, result objects.
- Logging: `LoggerMessage`/source-generated logging; guard expensive argument construction with `IsEnabled`.
- Threading: `System.Threading.Lock` (.NET 9+) instead of `lock (object)`.

## What the .NET 10 JIT already does (don't hand-optimize around it blindly)

- Escape analysis with stack allocation for small non-escaping arrays, delegates/closures, and enumerators of common collections (even when typed as `IEnumerable<T>`).
- Devirtualization/inlining of array interface calls; improved loop inversion and code layout; struct promotion in shared registers.
- LINQ `Contains` after `Distinct/OrderBy/Reverse/Union/Concat/Append/SelectMany` skips the intermediate work (orders of magnitude faster than .NET 9 in Microsoft's benchmarks).
- Limits: best-effort, depends on inlining/PGO/OSR, and never changes the algorithmic complexity of your code. Public APIs and hot paths should still be written allocation-aware.
