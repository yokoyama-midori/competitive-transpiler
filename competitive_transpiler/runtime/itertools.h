// ---------------------------------------------------------------------------
// itertools (the results are built as lists up front)
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_H_
#include "prelude.h"
#include "numeric_misc.h"
#include "concat.h"
#include "set_methods.h"
#include "range.h"
#include "vtuple.h"
#include "dict.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

template <typename T>
List<VTuple<T>> Permutations(const List<T>& list, Idx r) {
  const auto& v = list.vec();
  const int64_t n = static_cast<int64_t>(v.size());
  if (r < 0) r = n;
  List<VTuple<T>> result;
  if (r > n) return result;
  std::vector<int64_t> chosen;
  std::vector<char> used(static_cast<size_t>(n), 0);
  std::function<void()> rec = [&]() {
    if (static_cast<int64_t>(chosen.size()) == r) {
      std::vector<typename VTuple<T>::Slot> items;
      items.reserve(chosen.size());
      for (int64_t i : chosen) items.push_back(v[static_cast<size_t>(i)]);
      result.vec().push_back(VTuple<T>(std::move(items)));
      return;
    }
    for (int64_t i = 0; i < n; ++i) {
      if (used[static_cast<size_t>(i)]) continue;
      used[static_cast<size_t>(i)] = 1;
      chosen.push_back(i);
      rec();
      chosen.pop_back();
      used[static_cast<size_t>(i)] = 0;
    }
  };
  rec();
  return result;
}

template <typename T>
List<VTuple<T>> Combinations(const List<T>& list, Idx r) {
  const auto& v = list.vec();
  const int64_t n = static_cast<int64_t>(v.size());
  if (r < 0) Fatal("ValueError", "r must be non-negative");
  List<VTuple<T>> result;
  if (r > n) return result;
  std::vector<int64_t> idx(static_cast<size_t>(r));
  for (int64_t i = 0; i < r; ++i) idx[static_cast<size_t>(i)] = i;
  while (true) {
    std::vector<typename VTuple<T>::Slot> items;
    items.reserve(static_cast<size_t>(r));
    for (int64_t i : idx) items.push_back(v[static_cast<size_t>(i)]);
    result.vec().push_back(VTuple<T>(std::move(items)));
    int64_t pos = r - 1;
    while (pos >= 0 && idx[static_cast<size_t>(pos)] == pos + n - r) --pos;
    if (pos < 0) break;
    ++idx[static_cast<size_t>(pos)];
    for (int64_t j = pos + 1; j < r; ++j) {
      idx[static_cast<size_t>(j)] = idx[static_cast<size_t>(j - 1)] + 1;
    }
  }
  return result;
}

template <typename T>
List<VTuple<T>> CombinationsWithReplacement(const List<T>& list, Idx r) {
  const auto& v = list.vec();
  const int64_t n = static_cast<int64_t>(v.size());
  if (r < 0) Fatal("ValueError", "r must be non-negative");
  List<VTuple<T>> result;
  if (n == 0 && r > 0) return result;
  std::vector<int64_t> idx(static_cast<size_t>(r), 0);
  while (true) {
    std::vector<typename VTuple<T>::Slot> items;
    items.reserve(static_cast<size_t>(r));
    for (int64_t i : idx) items.push_back(v[static_cast<size_t>(i)]);
    result.vec().push_back(VTuple<T>(std::move(items)));
    int64_t pos = r - 1;
    while (pos >= 0 && idx[static_cast<size_t>(pos)] == n - 1) --pos;
    if (pos < 0) break;
    const int64_t next = idx[static_cast<size_t>(pos)] + 1;
    for (int64_t j = pos; j < r; ++j) idx[static_cast<size_t>(j)] = next;
  }
  return result;
}

// product(a, b, ...): a list of std::tuple, the last list varying fastest.
template <typename... Ts, size_t... I>
std::tuple<Ts...> ProductAt(const std::array<size_t, sizeof...(Ts)>& idx,
                            std::index_sequence<I...>,
                            const List<Ts>&... lists) {
  return std::tuple<Ts...>(static_cast<Ts>(lists.vec()[idx[I]])...);
}

template <typename... Ts>
List<std::tuple<Ts...>> Product(const List<Ts>&... lists) {
  constexpr size_t kN = sizeof...(Ts);
  List<std::tuple<Ts...>> result;
  const std::array<size_t, kN> sizes = {lists.vec().size()...};
  for (size_t s : sizes) {
    if (s == 0) return result;
  }
  std::array<size_t, kN> idx{};
  while (true) {
    result.vec().push_back(
        ProductAt<Ts...>(idx, std::make_index_sequence<kN>(), lists...));
    size_t pos = kN;
    bool advanced = false;
    while (pos > 0) {
      --pos;
      if (++idx[pos] < sizes[pos]) {
        advanced = true;
        break;
      }
      idx[pos] = 0;
    }
    if (!advanced) break;
  }
  return result;
}

// product(*lists): the number of lists is known at run time. Each result is a
// VTuple.
template <typename T>
List<VTuple<T>> ProductOfLists(const List<List<T>>& lists) {
  const auto& ls = lists.vec();
  const size_t n = ls.size();
  List<VTuple<T>> result;
  for (const auto& l : ls) {
    if (l.vec().empty()) return result;
  }
  std::vector<size_t> idx(n, 0);
  while (true) {
    std::vector<typename VTuple<T>::Slot> items;
    items.reserve(n);
    for (size_t i = 0; i < n; ++i) items.push_back(ls[i].vec()[idx[i]]);
    result.vec().push_back(VTuple<T>(std::move(items)));
    int64_t pos = static_cast<int64_t>(n) - 1;
    while (pos >= 0) {
      if (++idx[static_cast<size_t>(pos)] <
          ls[static_cast<size_t>(pos)].vec().size())
        break;
      idx[static_cast<size_t>(pos)] = 0;
      --pos;
    }
    if (pos < 0) break;
  }
  return result;
}

inline List<VTuple<Int>> ProductOfLists(const List<Range>& ranges) {
  List<List<Int>> lists;
  lists.vec().reserve(ranges.vec().size());
  for (const auto& r : ranges.vec()) lists.vec().push_back(RangeToList(r));
  return ProductOfLists(lists);
}

// product(a, repeat=n) with a run-time n.
template <typename T>
List<VTuple<T>> ProductRepeat(const List<T>& list, Idx n) {
  if (n < 0) Fatal("ValueError", "repeat argument cannot be negative");
  const auto& v = list.vec();
  List<VTuple<T>> result;
  std::vector<size_t> idx(static_cast<size_t>(n), 0);
  if (v.empty() && n > 0) return result;
  while (true) {
    std::vector<typename VTuple<T>::Slot> items;
    items.reserve(idx.size());
    for (size_t i : idx) items.push_back(v[i]);
    result.vec().push_back(VTuple<T>(std::move(items)));
    int64_t pos = n - 1;
    while (pos >= 0) {
      if (++idx[static_cast<size_t>(pos)] < v.size()) break;
      idx[static_cast<size_t>(pos)] = 0;
      --pos;
    }
    if (pos < 0) break;
  }
  return result;
}

// accumulate(list[, func][, initial=...])
template <typename Acc, typename T, typename F>
List<Acc> Accumulate(const List<T>& list, F f) {
  List<Acc> result;
  bool first = true;
  Acc acc{};
  for (const auto& x : list.vec()) {
    acc = first ? static_cast<Acc>(x) : static_cast<Acc>(f(acc, x));
    first = false;
    result.vec().push_back(acc);
  }
  return result;
}

template <typename Acc, typename T, typename F, typename I>
List<Acc> Accumulate(const List<T>& list, F f, const I& init) {
  List<Acc> result;
  Acc acc = static_cast<Acc>(init);
  result.vec().push_back(acc);
  for (const auto& x : list.vec()) {
    acc = static_cast<Acc>(f(acc, x));
    result.vec().push_back(acc);
  }
  return result;
}

template <typename A, typename B>
auto OpAdd(const A& a, const B& b) -> decltype(a + b);

template <typename Acc, typename T>
List<Acc> AccumulateAdd(const List<T>& list) {
  return Accumulate<Acc>(
      list, [](const auto& a, const auto& b) { return OpAdd(a, b); });
}

template <typename Acc, typename T, typename I>
List<Acc> AccumulateAdd(const List<T>& list, const I& init) {
  return Accumulate<Acc>(
      list, [](const auto& a, const auto& b) { return OpAdd(a, b); }, init);
}

// groupby(list[, key]): consecutive elements with equal keys.
template <typename T, typename F>
auto GroupByKey(const List<T>& list, F key) {
  using Slot = typename List<T>::Slot;
  using K = std::decay_t<decltype(key(std::declval<const Slot&>()))>;
  List<std::tuple<K, List<T>>> result;
  const auto& v = list.vec();
  size_t i = 0;
  while (i < v.size()) {
    K k = key(v[i]);
    List<T> group;
    while (i < v.size() && key(v[i]) == k) {
      group.vec().push_back(v[i]);
      ++i;
    }
    result.vec().emplace_back(k, group);
  }
  return result;
}

template <typename T>
List<std::tuple<T, List<T>>> GroupBy(const List<T>& list) {
  return GroupByKey(list, [](const auto& x) { return static_cast<T>(x); });
}

template <typename T, typename... Us>
List<T> Chain(const List<Us>&... lists) {
  List<T> result;
  (result.vec().insert(result.vec().end(), lists.vec().begin(),
                       lists.vec().end()),
   ...);
  return result;
}

// zip(*rows): the columns, as tuples whose length is decided at run time (the
// shortest row decides the count).
template <typename T, typename Outer>
List<VTuple<T>> ZipStar(const Outer& outer) {
  const auto rows = AsList(outer);
  std::vector<std::vector<T>> cols;
  size_t n = std::numeric_limits<size_t>::max();
  for (const auto& r : rows.vec()) {
    const auto inner = AsList(r);
    cols.emplace_back(inner.vec().begin(), inner.vec().end());
    n = std::min(n, cols.back().size());
  }
  List<VTuple<T>> result;
  if (cols.empty()) return result;
  for (size_t j = 0; j < n; ++j) {
    std::vector<T> column;
    for (const auto& c : cols) column.push_back(c[j]);
    result.vec().push_back(VTuple<T>(std::move(column)));
  }
  return result;
}

template <typename T>
class Iter;

// zip(*[iter(x)] * k): the same iterator may appear several times.  Pull one
// item from each entry in turn; copies of an Iter share their position.
template <typename T>
List<VTuple<T>> ZipStar(const List<Iter<T>>& outer) {
  List<VTuple<T>> result;
  if (outer.vec().empty()) return result;
  while (true) {
    std::vector<T> column;
    for (const auto& it : outer.vec()) {
      if (!it.HasNext()) return result;
      column.push_back(static_cast<T>(it.Next()));
    }
    result.vec().push_back(VTuple<T>(std::move(column)));
  }
}

// heapq.merge(*iterables): repeatedly takes the smallest head (the earlier
// iterable wins a tie), as CPython does.
template <typename T, typename... Us>
List<T> Merge(const List<Us>&... lists) {
  std::vector<std::vector<T>> parts = {
      std::vector<T>(lists.vec().begin(), lists.vec().end())...};
  std::vector<size_t> pos(parts.size(), 0);
  List<T> result;
  while (true) {
    int best = -1;
    for (size_t i = 0; i < parts.size(); ++i) {
      if (pos[i] < parts[i].size() &&
          (best < 0 || parts[i][pos[i]] < parts[best][pos[best]]))
        best = static_cast<int>(i);
    }
    if (best < 0) break;
    result.vec().push_back(parts[best][pos[best]++]);
  }
  return result;
}

// Iterating helper: a list stays as it is; other iterables are converted.
template <typename T>
List<T> IterList(const List<T>& list) {
  return list;
}

template <typename X>
auto IterList(const X& x) {
  if constexpr (IsNum<X>) {
    const char* type = std::is_same_v<X, bool>       ? "bool"
                       : std::is_floating_point_v<X> ? "float"
                                                     : "int";
    Fatal("TypeError", Str("'") + type + "' object is not iterable");
    return List<X>();
  } else {
    return AsList(x);
  }
}

// hash(x): like CPython for numbers (modulo 2**61 - 1, and -1 becomes -2;
// see the numeric hashers in dict.h, so hash(1) == hash(1.0) ==
// hash(1 + 0j)). Other types hash consistently within a run, but not
// necessarily to CPython's values.
template <typename T>
int64_t HashOf(const T& x) {
  if constexpr (std::is_integral_v<T>) {
    constexpr int64_t kModulus = (int64_t{1} << 61) - 1;
    const int64_t v = static_cast<int64_t>(x);
    int64_t h = v < 0 ? -((-(v + 1) + 1) % kModulus) : v % kModulus;
    return h == -1 ? -2 : h;
  } else {
    return static_cast<int64_t>(Hasher<T>()(x));
  }
}

// operator.add (the definitions are in 36_numeric_misc, because sum(x, start)
// also uses it)

// operator.sub and friends (also used when passed as functions).
template <typename A, typename B>
auto OpSub(const A& a, const B& b) -> decltype(a - b) {
  if constexpr (std::is_same_v<A, Int> && std::is_same_v<B, Int>) {
    return ISub(a, b);
  } else {
    return a - b;
  }
}
template <typename A, typename B>
auto OpMul(const A& a, const B& b) -> decltype(a * b) {
  if constexpr (std::is_same_v<A, Int> && std::is_same_v<B, Int>) {
    return IMul(a, b);
  } else {
    return a * b;
  }
}
template <typename T>
List<T> OpMul(const List<T>& a, Idx n) {
  return ListMul(a, n);
}
inline Str OpMul(const Str& a, Idx n) { return StrMul(a, n); }
template <typename A, typename B>
double OpTrueDiv(const A& a, const B& b) {
  if constexpr (IsInt<A> && IsInt<B>) {
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
    return TrueDiv(static_cast<Int>(a), static_cast<Int>(b));
#else
    return Div(static_cast<double>(a), static_cast<double>(b));
#endif
  } else {
    return FloatDiv(static_cast<double>(a), static_cast<double>(b));
  }
}
template <typename A, typename B>
auto OpFloorDiv(const A& a, const B& b) {
  if constexpr (IsInt<A> && IsInt<B>) {
    return FloorDiv(static_cast<Int>(a), static_cast<Int>(b));
  } else {
    return FloorDiv(static_cast<double>(a), static_cast<double>(b));
  }
}
// operator.and_, or_, xor, lshift, rshift (when passed as functions). bool with
// bool gives bool; integers give int64_t; sets give set operations.
template <typename A, typename B>
auto OpAnd(const A& a, const B& b) {
  if constexpr (std::is_same_v<A, bool> && std::is_same_v<B, bool>)
    return static_cast<bool>(a && b);
  else
    return static_cast<Int>(a) & static_cast<Int>(b);
}
template <typename T>
Set<T> OpAnd(const Set<T>& a, const Set<T>& b) {
  return Intersection(a, b);
}
template <typename A, typename B>
auto OpOr(const A& a, const B& b) {
  if constexpr (std::is_same_v<A, bool> && std::is_same_v<B, bool>)
    return static_cast<bool>(a || b);
  else
    return static_cast<Int>(a) | static_cast<Int>(b);
}
template <typename T>
Set<T> OpOr(const Set<T>& a, const Set<T>& b) {
  return Union(a, b);
}
template <typename A, typename B>
auto OpXor(const A& a, const B& b) {
  if constexpr (std::is_same_v<A, bool> && std::is_same_v<B, bool>)
    return static_cast<bool>(a != b);
  else
    return static_cast<Int>(a) ^ static_cast<Int>(b);
}
template <typename T>
Set<T> OpXor(const Set<T>& a, const Set<T>& b) {
  return SymmetricDifference(a, b);
}
template <typename A, typename B>
Int OpLShift(const A& a, const B& b) {
  return IShl(static_cast<Int>(a), static_cast<Int>(b));
}
template <typename A, typename B>
Int OpRShift(const A& a, const B& b) {
  return IShr(static_cast<Int>(a), static_cast<Int>(b));
}

template <typename A, typename B>
auto OpMod(const A& a, const B& b) {
  if constexpr (IsInt<A> && IsInt<B>) {
    return Mod(static_cast<Int>(a), static_cast<Int>(b));
  } else {
    return Mod(static_cast<double>(a), static_cast<double>(b));
  }
}

// sum(x) for a generic iterable (used when sum is passed as a function).
template <typename T>
auto SumOf(const List<T>& list) {
  using R = std::conditional_t<std::is_floating_point_v<T>, double, Int>;
  R total = 0;
  for (const auto& x : list.vec()) {
    if constexpr (std::is_same_v<R, Int>) {
      total = IAdd(total, static_cast<Int>(x));
    } else {
      total += static_cast<R>(x);
    }
  }
  return total;
}

// chain.from_iterable(outer): T is the element type of the result.
template <typename T, typename Outer>
List<T> ChainFrom(const Outer& outer) {
  List<T> result;
  const auto lists = IterList(outer);
  for (const auto& inner : lists.vec()) {
    const auto items = IterList(inner);
    result.vec().insert(result.vec().end(), items.vec().begin(),
                        items.vec().end());
  }
  return result;
}

template <typename T>
List<T> ChainFrom(const List<Range>& outer) {
  List<T> result;
  for (const auto& r : outer.vec()) {
    List<Int> values = RangeToList(r);
    for (const auto& value : values.vec()) result.vec().push_back(value);
  }
  return result;
}

template <typename T>
List<std::tuple<T, T>> Pairwise(const List<T>& list) {
  List<std::tuple<T, T>> result;
  const auto& v = list.vec();
  for (size_t i = 0; i + 1 < v.size(); ++i)
    result.vec().emplace_back(v[i], v[i + 1]);
  return result;
}

template <typename F, typename... Ts, size_t... I>
List<std::tuple<Ts...>> ZipLongestImpl(
    const F& fill, size_t n, const std::tuple<const List<Ts>&...>& lists,
    std::index_sequence<I...>) {
  List<std::tuple<Ts...>> result;
  result.vec().reserve(n);
  for (size_t i = 0; i < n; ++i) {
    result.vec().push_back(std::make_tuple((i < std::get<I>(lists).vec().size()
                                                ? std::get<I>(lists).vec()[i]
                                                : static_cast<Ts>(fill))...));
  }
  return result;
}

template <typename F, typename... Ts>
List<std::tuple<Ts...>> ZipLongest(const F& fill, const List<Ts>&... lists) {
  const size_t n = std::max({lists.vec().size()...});
  return ZipLongestImpl(fill, n, std::tie(lists...),
                        std::index_sequence_for<Ts...>{});
}

template <typename T, typename U>
List<T> Compress(const List<T>& data, const List<U>& selectors) {
  List<T> result;
  const auto& d = data.vec();
  const auto& s = selectors.vec();
  const size_t n = std::min(d.size(), s.size());
  for (size_t i = 0; i < n; ++i) {
    if (Truth(s[i])) result.vec().push_back(d[i]);
  }
  return result;
}

// Lazy iterators for count, cycle, repeat, and islice. They pull values on
// demand, so infinite sequences are never materialized.

template <typename T>
Iter<T> CountIter(const T& start, const T& step) {
  return Iter<T>::FromPull(
      [value = start, step = step,
       first = true]() mutable -> std::optional<typename Iter<T>::Slot> {
        if (!first) value = value + step;
        first = false;
        return static_cast<typename Iter<T>::Slot>(value);
      });
}

template <typename T>
Iter<T> RepeatForever(const T& value) {
  return Iter<T>::FromPull([value]() -> std::optional<typename Iter<T>::Slot> {
    return static_cast<typename Iter<T>::Slot>(value);
  });
}

template <typename T>
Iter<T> RepeatIter(const T& value, const Int& times) {
  return Iter<T>::FromPull(
      [value = value,
       remaining = times]() mutable -> std::optional<typename Iter<T>::Slot> {
        if (remaining <= Int(0)) return std::nullopt;
        remaining = remaining - Int(1);
        return static_cast<typename Iter<T>::Slot>(value);
      });
}

// cycle: yields the cached items as they are consumed, then repeats the cache
// forever. An empty input yields nothing.
template <typename C>
class CycleCursor {
 public:
  using Elem = typename C::Elem;
  using Slot = typename Iter<Elem>::Slot;

  explicit CycleCursor(C cursor) : cursor_(std::move(cursor)) {}

  std::optional<Slot> operator()() {
    if (!exhausted_) {
      auto value = cursor_();
      if (value) {
        items_.push_back(*value);
        return value;
      }
      exhausted_ = true;
    }
    if (items_.empty()) return std::nullopt;
    Slot value = items_[index_];
    if (++index_ == items_.size()) index_ = 0;
    return value;
  }

 private:
  C cursor_;
  std::vector<Slot> items_;
  size_t index_ = 0;
  bool exhausted_ = false;
};

template <typename C>
Iter<typename C::Elem> Cycle(C cursor) {
  return BoxCursor(CycleCursor<C>(std::move(cursor)));
}

// islice(iterable, start, stop, step): start and stop are optional and step is
// a positive optional. The bounds are validated when the iterator is created.
template <typename C>
class IsliceCursor {
 public:
  using Elem = typename C::Elem;
  using Slot = typename Iter<Elem>::Slot;

  IsliceCursor(C cursor, const std::optional<Int>& start,
               const std::optional<Int>& stop, const std::optional<Int>& step)
      : cursor_(std::move(cursor)),
        start_(start.value_or(Int(0))),
        stop_(stop),
        step_(step.value_or(Int(1))),
        remaining_(start_) {
    const Int kMax = Int(std::numeric_limits<int64_t>::max());
    if (start_ < Int(0) || start_ > kMax) {
      Fatal("ValueError",
            "Indices for islice() must be None or an integer: 0 <= x <= "
            "sys.maxsize.");
    }
    if (stop_ && (*stop_ < Int(0) || *stop_ > kMax)) {
      Fatal("ValueError",
            "Stop argument for islice() must be None or an integer: 0 <= x "
            "<= sys.maxsize.");
    }
    if (step_ <= Int(0) || step_ > kMax) {
      Fatal("ValueError",
            "Step for islice() must be a positive integer or None.");
    }
  }

  std::optional<Slot> operator()() {
    if (done_) return std::nullopt;
    while (remaining_ > Int(0)) {
      // The initial start items are consumed even when stop is smaller, but
      // later skips stop at stop as in CPython.
      if (!initial_ && stop_ && position_ >= *stop_) {
        done_ = true;
        return std::nullopt;
      }
      if (!cursor_()) {
        done_ = true;
        return std::nullopt;
      }
      position_ = position_ + Int(1);
      remaining_ = remaining_ - Int(1);
    }
    initial_ = false;
    if (stop_ && position_ >= *stop_) {
      done_ = true;
      return std::nullopt;
    }
    auto value = cursor_();
    if (!value) {
      done_ = true;
      return std::nullopt;
    }
    position_ = position_ + Int(1);
    remaining_ = step_ - Int(1);
    return value;
  }

 private:
  C cursor_;
  Int start_;
  std::optional<Int> stop_;
  Int step_;
  Int position_ = Int(0);
  Int remaining_;
  bool initial_ = true;
  bool done_ = false;
};

template <typename C>
Iter<typename C::Elem> Islice(C cursor, const std::optional<Int>& start,
                              const std::optional<Int>& stop,
                              const std::optional<Int>& step) {
  return BoxCursor(IsliceCursor<C>(std::move(cursor), start, stop, step));
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_H_
