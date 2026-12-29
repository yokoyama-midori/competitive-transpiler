// ---------------------------------------------------------------------------
// slice assignment and `del` for lists and dicts
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ERASE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ERASE_H_
#include "prelude.h"
#include "index_slice.h"
#include "exceptions.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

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
void DictDelItem(const Dict<K, V>& dict,
                 const typename Identity<K>::Type& key) {
  // Deleting a missing key is silent for Counter (mode 2) only.
  if (!dict.Erase(key) && dict.Mode() != 2) RaiseKeyError(key);
}

template <typename K, typename V, typename = std::enable_if_t<IsInt<K>>>
void DictDelItem(const Dict<K, V>& dict, double key) {
  K converted;
  if (IntegralFloatKey(key, converted)) {
    DictDelItem(dict, converted);
    return;
  }
  if (dict.Mode() == 2) return;
  RaiseKeyError(key);
}

#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
template <typename K, typename V,
          typename = std::enable_if_t<IsInt<K> || std::is_floating_point_v<K>>>
void DictDelItem(const Dict<K, V>& dict, Complex key) {
  K converted;
  if (ComplexKey(key, converted)) {
    DictDelItem(dict, converted);
    return;
  }
  if (dict.Mode() == 2) return;
  RaiseKeyError(key);
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
template <typename V, typename Probe,
          typename = std::enable_if_t<std::is_same_v<std::decay_t<Probe>, Int>>>
void DictDelItem(const Dict<Complex, V>& dict, const Probe& key) {
  Complex converted;
  if (ComplexKey(key, converted)) {
    DictDelItem(dict, converted);
    return;
  }
  if (dict.Mode() == 2) return;
  RaiseKeyError(key);
}
#endif
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS

template <typename T>
void ListDelItem(const List<T>& list, Idx i) {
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
}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ERASE_H_
