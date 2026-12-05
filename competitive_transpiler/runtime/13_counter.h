// ---------------------------------------------------------------------------
// collections.Counter
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_13_COUNTER_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_13_COUNTER_H_
#include "00_prelude.h"
#include "08_index_slice.h"
#include "12_dict_methods.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

template <typename T>
Dict<T, Int> CounterOf(const List<T>& list) {
  Dict<T, Int> counts(2);
  for (const auto& x : list.vec()) counts.Upsert(x, 0) += 1;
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

template <typename K, typename V>
List<K> Keys(const Dict<K, V>& dict) {
  return AsList(dict);
}

template <typename K, typename V>
List<V> Values(const Dict<K, V>& dict) {
  List<V> result;
  dict.ForEach([&](const typename Dict<K, V>::Entry& e) {
    result.vec().push_back(e.second);
  });
  return result;
}

template <typename K, typename V>
List<std::tuple<K, V>> Items(const Dict<K, V>& dict) {
  List<std::tuple<K, V>> result;
  dict.ForEach([&](const typename Dict<K, V>::Entry& e) {
    result.vec().push_back(std::make_tuple(e.first, e.second));
  });
  return result;
}

// `del container[key]`
// a[lo:hi:step] = values. A plain slice (step 1) may change the length; an
// extended slice needs equal sizes.
template <typename T, typename U>
void SliceAssign(const List<T>& list, std::optional<int64_t> lo,
                 std::optional<int64_t> hi, std::optional<int64_t> step,
                 const List<U>& values) {
  using Slot = typename List<T>::Slot;
  auto& v = list.vec();
  const SliceBounds b =
      SliceIndices(static_cast<int64_t>(v.size()), lo, hi, step);
  std::vector<Slot> items;  // copied first: a[:] = a
  items.reserve(values.vec().size());
  for (const auto& x : values.vec()) items.push_back(static_cast<Slot>(x));
  if (b.step == 1) {
    // Overwrite the common part in place, then erase the rest of the range or
    // insert the rest of the items. The elements after the range are shifted at
    // most once, and not at all when the sizes are equal.
    const size_t n = std::min(items.size(), static_cast<size_t>(b.length));
    for (size_t i = 0; i < n; i++)
      v[static_cast<size_t>(b.start) + i] = std::move(items[i]);
    if (items.size() < static_cast<size_t>(b.length)) {
      v.erase(v.begin() + b.start + static_cast<int64_t>(n),
              v.begin() + b.start + b.length);
    } else if (items.size() > n) {
      v.insert(v.begin() + b.start + static_cast<int64_t>(n),
               std::make_move_iterator(items.begin() + n),
               std::make_move_iterator(items.end()));
    }
    return;
  }
  if (static_cast<int64_t>(items.size()) != b.length) {
    Fatal("ValueError",
          "attempt to assign sequence of size " + std::to_string(items.size()) +
              " to extended slice of size " + std::to_string(b.length));
  }
  for (int64_t i = 0; i < b.length; i++)
    v[static_cast<size_t>(b.start + i * b.step)] =
        items[static_cast<size_t>(i)];
}

// del a[lo:hi:step]
template <typename T>
void DelSlice(const List<T>& list, std::optional<int64_t> lo,
              std::optional<int64_t> hi, std::optional<int64_t> step) {
  auto& v = list.vec();
  const SliceBounds b =
      SliceIndices(static_cast<int64_t>(v.size()), lo, hi, step);
  if (b.step == 1) {
    v.erase(v.begin() + b.start, v.begin() + b.start + b.length);
    return;
  }
  std::vector<int64_t> positions;
  for (int64_t i = 0; i < b.length; i++)
    positions.push_back(b.start + i * b.step);
  std::sort(positions.begin(), positions.end());
  for (size_t k = positions.size(); k-- > 0;) v.erase(v.begin() + positions[k]);
}

template <typename K, typename V>
void DelItem(const Dict<K, V>& dict, const typename Identity<K>::Type& key) {
  if (!dict.Erase(key)) RaiseKeyError(key);
}

template <typename T>
void DelItem(const List<T>& list, Idx i) {
  const auto index = static_cast<size_t>(
      NormalizeIndex(i, list.size(), "list assignment index out of range"));
  list.vec().erase(list.vec().begin() + static_cast<std::ptrdiff_t>(index));
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
template <typename T, typename U>
void SliceAssign(const List<T>& list, const std::optional<Int>& lo,
                 const std::optional<Int>& hi, const std::optional<Int>& step,
                 const List<U>& values) {
  SliceAssign(list, BoundOf(lo), BoundOf(hi), BoundOf(step), values);
}
#endif

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
template <typename T>
void DelSlice(const List<T>& list, const std::optional<Int>& lo,
              const std::optional<Int>& hi, const std::optional<Int>& step) {
  DelSlice(list, BoundOf(lo), BoundOf(hi), BoundOf(step));
}
#endif

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_13_COUNTER_H_
