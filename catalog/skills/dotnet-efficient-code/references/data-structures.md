# Data structures and complexity (.NET 10)

Contents: complexity table · choosing a collection · O(n²)→O(n) patterns · frozen collections · alternate lookup · caveats

## Complexity table (from official API docs)

| Operation | Type | Complexity |
|---|---|---|
| Membership | `List<T>.Contains/IndexOf` | O(n) (linear search) |
| Membership | `HashSet<T>.Contains`, `Add` | O(1); `Add` is O(n) when the set must resize |
| Lookup by key | `Dictionary<K,V>` | close to O(1) (hash table) |
| Lookup by key, sorted | `SortedDictionary`, `SortedSet` | O(log n) |
| Sorted search | `List<T>.BinarySearch`, `Array.BinarySearch` | O(log n) (data must be sorted) |
| Append | `List<T>.Add` | O(1) amortized; O(n) on reallocation |
| Insert/remove in the middle | `List<T>.Insert`, `RemoveAt` | O(n) |
| FIFO | `Queue<T>.Enqueue/Dequeue` | O(1) (O(n) on reallocation) |
| LIFO | `Stack<T>` | O(1) |
| Priority | `PriorityQueue<E,P>` Enqueue/Dequeue | O(log n); `Remove(element)` is O(n) |
| Index | `ImmutableArray<T>[i]` O(1) vs `ImmutableList<T>[i]` O(log n) | `Add`: O(n) vs O(log n) |
| Insert at known node | `LinkedList<T>.AddFirst/AddLast` | O(1), but cache-unfriendly; rarely beats `List`/`Queue` |
| Ordered + key lookup | `OrderedDictionary<K,V>` (.NET 9) | hash lookup + index access; .NET 10 `TryAdd/TryGetValue` overloads return the index to avoid a second lookup |

`Dictionary`/`HashSet` figures are expected/average: a poor `GetHashCode`, hostile keys, or collisions degrade them, and the real cost also scales with key length (strings) and cache behavior.

## Choosing a collection

- Need "is X in this set?" / dedupe / set algebra → `HashSet<T>` (`UnionWith`, `IntersectWith`, `ExceptWith`, `Overlaps`).
- Need "find item by key" → `Dictionary<K,V>`; one key → many values → `ToLookup` (immutable `ILookup`) or `Dictionary<K, List<V>>`.
- Need sorted iteration + range queries → `SortedSet`/`SortedDictionary`, or sort a list once + `BinarySearch`.
- Need index-based, append-mostly, iteration-heavy → `List<T>` / `T[]` / `ImmutableArray<T>`.
- Need queue/stack semantics → `Queue<T>`/`Stack<T>` (do not use `List.RemoveAt(0)`, it is O(n)).
- Need top-k / scheduling → `PriorityQueue`.
- Small dense integer/enum keys → `T[]`/`bool[]` indexed by value, `BitArray`, or a `[Flags]` enum with bit operations (true O(1), no hashing).
- Thread-shared read-only data → `FrozenDictionary/FrozenSet`, `ImmutableArray`.
- Thread-shared mutable data → `ConcurrentDictionary` (use `GetOrAdd(key, static (k, arg) => ..., arg)` to avoid closure allocations), or lock around a plain collection.

## O(n²) → O(n) patterns

| Smell | Fix |
|---|---|
| `foreach a in A { B.FirstOrDefault(b => b.Id == a.Id) }` | `var byId = B.ToDictionary(b => b.Id);` once, then `byId.TryGetValue(a.Id, out var b)`. Use `ToLookup` if keys repeat; handle duplicate keys explicitly (`ToDictionary` throws). |
| `foreach x in items { if (other.Contains(x)) ... }` with `other` a list | `var set = other.ToHashSet(comparer);` once. |
| `list.Distinct()` inside a loop / repeated `Contains` to dedupe | Single `HashSet` pass: `if (seen.Add(x)) result.Add(x);` |
| `for … list.Remove(x)` / `RemoveAt` in loop | `list.RemoveAll(pred)`, or build a new filtered list. |
| `str += s` in a loop | `StringBuilder` / `string.Join`. |
| Repeated range sums over an array | Prefix sums: O(n) build, O(1) query. |
| Repeated "is sorted data containing X" | Sort once, `BinarySearch` per query (O(log n)). |
| `OrderBy(...).First()` for min/max | `MinBy/MaxBy` (O(n)). |
| `GroupBy(k).Select(g => g.Count())` | `CountBy(k)` (.NET 9+); `AggregateBy` for other folds. |
| Per-item query to a database/service | Load the needed keys in one batched/filtered query, then join in memory using a dictionary. |
| Nested loops comparing two sequences pairwise | Two-pointer on sorted spans, or hash join. |

## FrozenDictionary / FrozenSet (.NET 8+, faster in .NET 10)

- Purpose: created once (often at startup), read for the rest of the process. Construction is deliberately more expensive (it analyzes keys to pick a specialized implementation); lookups are faster than `Dictionary`/`HashSet`.
- Use only with **trusted keys** (key shape affects construction time) and data that does not change. Building one per request defeats the purpose.
- .NET 10: specializations for integral keys up to 32 bits and enums; when values are dense, the lookup is an array index.
- Typical declaration:

```csharp
private static readonly FrozenSet<string> ValidCodes =
    new[] { "A1", "B2", "C3" }.ToFrozenSet(StringComparer.OrdinalIgnoreCase);

private static readonly FrozenDictionary<MyEnum, string> Labels =
    Enum.GetValues<MyEnum>().ToFrozenDictionary(e => e, e => e.ToString());
```

Choose a plain `HashSet`/`Dictionary` when the set is small, short-lived, rebuilt often, or mutated.

## Alternate lookup (.NET 9+)

Look up a `string`-keyed `Dictionary`, `HashSet`, or frozen collection with a `ReadOnlySpan<char>` without allocating a substring:

```csharp
var lookup = dict.GetAlternateLookup<ReadOnlySpan<char>>();
if (lookup.TryGetValue(text.AsSpan(0, 5), out var value)) { ... }
```

The comparer must support the alternate key type (the default and `StringComparer.Ordinal`/`OrdinalIgnoreCase` do).

## Get-or-create-and-update with one lookup

```csharp
ref int count = ref CollectionsMarshal.GetValueRefOrAddDefault(counts, key, out _);
count++;
```

Do not add or remove entries in the dictionary while the `ref` is alive.

## Caveats when swapping structures

- Iteration order of `HashSet`/`Dictionary` is unspecified; if code depends on insertion order, keep a `List` for order or use `OrderedDictionary<K,V>`.
- Equality semantics come from the comparer; keep the comparer the same as the code being replaced (culture, case).
- Sets collapse duplicates; `Dictionary.Add`/`ToDictionary` throw on duplicate keys — decide the policy (first wins, last wins, aggregate).
- Value types used as keys need proper `Equals`/`GetHashCode`/`IEquatable<T>`.
- Tiny inputs: keep the simple array scan.
