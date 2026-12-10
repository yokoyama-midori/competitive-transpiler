// ---------------------------------------------------------------------------
// collections.Counter
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_COUNTER_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_COUNTER_H_
#include "prelude.h"
#include "list.h"
#include "dict.h"
#include "int_arith.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

template <typename T>
Dict<T, Int> CounterOf(const List<T>& list) {
  Dict<T, Int> counts(2);
  for (const auto& x : list.vec()) counts.Upsert(x, 0) += 1;
  return counts;
}

template <typename K, typename V>
Dict<K, Int> CounterFromDict(const Dict<K, V>& other) {
  Dict<K, Int> counts(2);
  other.ForEach([&](const typename Dict<K, V>::Entry& e) {
    counts.Upsert(e.first, 0) += e.second;
  });
  return counts;
}

template <typename K, typename T>
void CounterUpdate(const Dict<K, Int>& counts, const List<T>& list) {
  for (const auto& x : list.vec()) counts.Upsert(x, 0) += 1;
}

template <typename K, typename V>
void CounterUpdate(const Dict<K, Int>& counts, const Dict<K, V>& other) {
  other.ForEach([&](const typename Dict<K, V>::Entry& e) {
    counts.Upsert(e.first, 0) += e.second;
  });
}

template <typename K, typename T>
void CounterSubtract(const Dict<K, Int>& counts, const List<T>& list) {
  for (const auto& x : list.vec()) counts.Upsert(x, 0) -= 1;
}

template <typename K, typename V>
void CounterSubtract(const Dict<K, Int>& counts, const Dict<K, V>& other) {
  other.ForEach([&](const typename Dict<K, V>::Entry& e) {
    counts.Upsert(e.first, 0) -= e.second;
  });
}

// Binary Counter operations (+, -, &, |) keep only positive counts; a missing
// key counts as 0.
template <typename K, typename F>
Dict<K, Int> CounterCombine(const Dict<K, Int>& a, const Dict<K, Int>& b,
                            F combine) {
  Dict<K, Int> result(2);
  a.ForEach([&](const typename Dict<K, Int>::Entry& e) {
    const auto* other = b.Find(e.first);
    const Int v = combine(e.second, other != nullptr ? other->second : Int(0));
    if (v > Int(0)) result.Upsert(e.first, v);
  });
  b.ForEach([&](const typename Dict<K, Int>::Entry& e) {
    if (a.Find(e.first) == nullptr) {
      const Int v = combine(Int(0), e.second);
      if (v > Int(0)) result.Upsert(e.first, v);
    }
  });
  return result;
}

template <typename K>
Dict<K, Int> CounterAdd(const Dict<K, Int>& a, const Dict<K, Int>& b) {
  return CounterCombine(a, b, [](const Int& x, const Int& y) { return x + y; });
}

template <typename K>
Dict<K, Int> CounterSub(const Dict<K, Int>& a, const Dict<K, Int>& b) {
  return CounterCombine(a, b, [](const Int& x, const Int& y) { return x - y; });
}

template <typename K>
Dict<K, Int> CounterAnd(const Dict<K, Int>& a, const Dict<K, Int>& b) {
  return CounterCombine(
      a, b, [](const Int& x, const Int& y) { return x < y ? x : y; });
}

template <typename K>
Dict<K, Int> CounterOr(const Dict<K, Int>& a, const Dict<K, Int>& b) {
  return CounterCombine(
      a, b, [](const Int& x, const Int& y) { return x < y ? y : x; });
}

template <typename K>
Dict<K, Int> CounterPos(const Dict<K, Int>& a) {
  return CounterCombine(a, Dict<K, Int>(2),
                        [](const Int& x, const Int&) { return x; });
}

template <typename K>
Dict<K, Int> CounterNeg(const Dict<K, Int>& a) {
  return CounterCombine(a, Dict<K, Int>(2),
                        [](const Int& x, const Int&) { return -x; });
}

// In-place variants (+=, -=, &=, |=): replace the contents so aliases observe
// the change.
template <typename K, typename F>
void CounterCombineInPlace(const Dict<K, Int>& self, const Dict<K, Int>& other,
                           F combine) {
  Dict<K, Int> result = CounterCombine(self, other, combine);
  self.Clear();
  result.ForEach([&](const typename Dict<K, Int>::Entry& e) {
    self.Upsert(e.first, e.second);
  });
}

template <typename K>
void CounterIAdd(const Dict<K, Int>& self, const Dict<K, Int>& other) {
  CounterCombineInPlace(self, other,
                        [](const Int& x, const Int& y) { return x + y; });
}

template <typename K>
void CounterISub(const Dict<K, Int>& self, const Dict<K, Int>& other) {
  CounterCombineInPlace(self, other,
                        [](const Int& x, const Int& y) { return x - y; });
}

template <typename K>
void CounterIAnd(const Dict<K, Int>& self, const Dict<K, Int>& other) {
  CounterCombineInPlace(
      self, other, [](const Int& x, const Int& y) { return x < y ? x : y; });
}

template <typename K>
void CounterIOr(const Dict<K, Int>& self, const Dict<K, Int>& other) {
  CounterCombineInPlace(
      self, other, [](const Int& x, const Int& y) { return x < y ? y : x; });
}

// most_common(n): sorted by count, descending; ties keep insertion order.
template <typename K>
List<std::tuple<K, Int>> MostCommon(const Dict<K, Int>& counts, Idx n) {
  std::vector<std::pair<K, Int>> entries;
  counts.ForEach([&](const typename Dict<K, Int>::Entry& e) {
    entries.emplace_back(e.first, e.second);
  });
  std::stable_sort(
      entries.begin(), entries.end(),
      [](const auto& a, const auto& b) { return a.second > b.second; });
  List<std::tuple<K, Int>> result;
  for (const auto& e : entries) {
    if (n >= 0 && static_cast<int64_t>(result.vec().size()) >= n) break;
    result.vec().emplace_back(e.first, e.second);
  }
  return result;
}

template <typename K>
List<K> Elements(const Dict<K, Int>& counts) {
  List<K> result;
  counts.ForEach([&](const typename Dict<K, Int>::Entry& e) {
    for (Int i = 0; i < e.second; i = i + Int(1))
      result.vec().push_back(e.first);
  });
  return result;
}

template <typename K>
Int Total(const Dict<K, Int>& counts) {
  Int total = 0;
  counts.ForEach(
      [&](const typename Dict<K, Int>::Entry& e) { total += e.second; });
  return total;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_COUNTER_H_
