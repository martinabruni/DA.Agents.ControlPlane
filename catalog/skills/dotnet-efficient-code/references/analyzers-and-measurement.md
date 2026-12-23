# Enforcing and measuring efficiency

Contents: analyzers · configuration · measuring · reporting results

## Performance analyzers (built into the .NET SDK, no extra package)

Rules worth enabling as warnings (names from the official "Performance rules" list):

| Rule | What it catches |
|---|---|
| CA1825 | zero-length array allocations → `Array.Empty<T>()` / `[]` |
| CA1826, CA1827, CA1829, CA1836, CA1860 | LINQ `Count()/Any()/First()` where a property (`Count`, `Length`, `IsEmpty`) exists |
| CA1841 | `dict.Keys.Contains` → `ContainsKey` |
| CA1845, CA1846 | `Substring` → `AsSpan`, span-based `string.Concat` |
| CA1831–CA1833 | range indexer on string/array copies → `AsSpan` |
| CA1851 | possible multiple enumeration of `IEnumerable` |
| CA1853, CA1854, CA1864, CA1868 | redundant `ContainsKey`/`Contains` before `Remove`/indexer/`Add` |
| CA1859 | use concrete types instead of interfaces where possible |
| CA1861, CA1878 | constant arrays passed as arguments / readonly array fields |
| CA1862 | `ToLower()/ToUpper()` for case-insensitive compare → `StringComparison` |
| CA1863 | use `CompositeFormat` |
| CA1869 | cache and reuse `JsonSerializerOptions` |
| CA1870 | use a cached `SearchValues` |
| CA1874, CA1875 | `Regex.IsMatch` / `Regex.Count` |
| CA1848, CA1873 | `LoggerMessage` delegates / avoid expensive logging arguments |
| CA1822, CA1852, CA1802, CA1810 | `static` members, sealed internal types, `const`, inline static init |

## Configuration

Prefer the project's existing `.editorconfig` / `Directory.Build.props` conventions. If none exist for analyzers, propose (don't force) something like:

```xml
<!-- Directory.Build.props -->
<PropertyGroup>
  <AnalysisLevel>latest-recommended</AnalysisLevel>
  <EnforceCodeStyleInBuild>true</EnforceCodeStyleInBuild>
</PropertyGroup>
```

```ini
# .editorconfig
[*.cs]
dotnet_diagnostic.CA1827.severity = warning
dotnet_diagnostic.CA1829.severity = warning
dotnet_diagnostic.CA1851.severity = warning
dotnet_diagnostic.CA1854.severity = warning
dotnet_diagnostic.CA1862.severity = warning
dotnet_diagnostic.CA1864.severity = warning
dotnet_diagnostic.CA1868.severity = warning
dotnet_diagnostic.CA1870.severity = warning
```

Turn rules on incrementally: enabling many at once on a large codebase produces a wall of warnings; enable a few, fix, then continue. Don't add `TreatWarningsAsErrors` for these without the team agreeing.

## Measuring

Reasoning from complexity is enough to justify replacing an obvious O(n·m) scan; use measurement to justify anything subtler or to quantify the gain.

**BenchmarkDotNet** (the reliable way). Create a separate console project (don't add it to the production solution unless the team wants it):

```csharp
using BenchmarkDotNet.Attributes;
using BenchmarkDotNet.Running;

BenchmarkRunner.Run<Bench>();

[MemoryDiagnoser]
public class Bench
{
    [Params(100, 10_000)] public int N;
    private string[] _items = default!, _queries = default!;
    private HashSet<string> _set = default!;

    [GlobalSetup]
    public void Setup()
    {
        _items = Enumerable.Range(0, N).Select(i => $"ID{i:D6}").ToArray();
        _queries = Enumerable.Range(0, N).Select(i => $"ID{(i * 7) % (2 * N):D6}").ToArray();
        _set = new(_items, StringComparer.Ordinal);
    }

    [Benchmark(Baseline = true)] public int ListContains() { int c = 0; foreach (var q in _queries) if (Array.IndexOf(_items, q) >= 0) c++; return c; }
    [Benchmark] public int HashSetContains() { int c = 0; foreach (var q in _queries) if (_set.Contains(q)) c++; return c; }
}
```

Run with `dotnet run -c Release`. Vary `N` so the complexity difference is visible, and read the `Allocated` column for allocation changes.

**Quick sanity check** (when BenchmarkDotNet is overkill): a Release-build console with a `Stopwatch`, a warm-up call, and several repetitions. Treat it as indicative only; never compare Debug builds.

**Production evidence**: `dotnet-counters` (GC/allocation rate), `dotnet-trace`, or the profiler in the IDE for real workloads. When the time is dominated by I/O (database, HTTP), CPU-level changes will not move the needle — fix round trips first.

## Reporting results

- Separate **guaranteed** facts (documented complexity), **measured** facts (state the method and environment), and **expected** effects (inference).
- Include the assumptions on data size and access pattern that the recommendation depends on.
- List behavior changes the swap might introduce (ordering, duplicates, comparer, mutability, thread-safety).
