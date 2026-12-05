// ---------------------------------------------------------------------------
// list methods
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_11_LIST_METHODS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_11_LIST_METHODS_H_
#include "00_prelude.h"
#include "10_iter_helpers.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

template <typename T, typename U>
void Append(const List<T>& list, const U& x) {
  list.vec().push_back(x);
}

template <typename T>
typename List<T>::Slot Pop(const List<T>& list) {
  if (list.vec().empty()) Fatal("IndexError", "pop from empty list");
  auto value = list.vec().back();
  list.vec().pop_back();
  return value;
}

template <typename T>
typename List<T>::Slot Pop(const List<T>& list, Idx idx) {
  int64_t i = idx;
  if (list.vec().empty()) Fatal("IndexError", "pop from empty list");
  const auto index = static_cast<size_t>(
      NormalizeIndex(i, list.size(), "pop index out of range"));
  auto value = list.vec()[index];
  list.vec().erase(list.vec().begin() + static_cast<std::ptrdiff_t>(index));
  return value;
}

template <typename T, typename U>
void Insert(const List<T>& list, Idx idx, const U& x) {
  int64_t i = idx;
  const int64_t n = list.size();
  if (i < 0) {
    i += n;
    if (i < 0) i = 0;
  }
  if (i > n) i = n;
  list.vec().insert(list.vec().begin() + static_cast<std::ptrdiff_t>(i), x);
}

template <typename T, typename U>
void Extend(const List<T>& list, const List<U>& other) {
  // Copy first so that list.extend(list) works. The elements are converted
  // to T (for example, tuples into an Optional list of tuples).
  std::vector<typename List<U>::Slot> copy(other.vec());
  for (auto& x : copy) list.vec().push_back(x);
}

template <typename T>
void Clear(const List<T>& list) {
  list.vec().clear();
}

template <typename T>
void RepeatInPlace(const List<T>& list, Idx n) {
  if (n <= 0) {
    list.vec().clear();
    return;
  }
  const std::vector<typename List<T>::Slot> copy(list.vec());
  for (int64_t k = 1; k < n; ++k) {
    list.vec().insert(list.vec().end(), copy.begin(), copy.end());
  }
}

template <typename T>
List<T> Copy(const List<T>& list) {
  List<T> result;
  result.vec() = list.vec();
  return result;
}

template <typename T>
void Reverse(const List<T>& list) {
  std::reverse(list.vec().begin(), list.vec().end());
}

template <typename T>
void Sort(const List<T>& list, bool reverse) {
  if (reverse) {
    std::stable_sort(list.vec().begin(), list.vec().end(),
                     [](const auto& a, const auto& b) { return b < a; });
  } else {
    std::stable_sort(list.vec().begin(), list.vec().end());
  }
}

// list.sort(key=...) and sorted(..., key=...): the key function is called once
// per element; the sort is stable (also with reverse=True).
template <typename T, typename F>
void SortBy(const List<T>& list, F key, bool reverse) {
  using Slot = typename List<T>::Slot;
  using K = std::decay_t<decltype(key(std::declval<const Slot&>()))>;
  auto& v = list.vec();
  std::vector<std::pair<K, size_t>> keyed;
  keyed.reserve(v.size());
  for (size_t i = 0; i < v.size(); ++i) keyed.emplace_back(key(v[i]), i);
  if (reverse) {
    std::stable_sort(
        keyed.begin(), keyed.end(),
        [](const auto& a, const auto& b) { return b.first < a.first; });
  } else {
    std::stable_sort(
        keyed.begin(), keyed.end(),
        [](const auto& a, const auto& b) { return a.first < b.first; });
  }
  std::vector<Slot> sorted;
  sorted.reserve(v.size());
  for (auto& entry : keyed) sorted.push_back(std::move(v[entry.second]));
  v = std::move(sorted);
}

// list.sort(key=cmp_to_key(cmp)) and sorted(..., key=cmp_to_key(cmp)): cmp(a,
// b) < 0 means a comes first.
template <typename T, typename F>
void SortCmp(const List<T>& list, F cmp, bool reverse) {
  auto& v = list.vec();
  if (reverse) {
    std::stable_sort(v.begin(), v.end(), [&](const auto& a, const auto& b) {
      return cmp(b, a) < 0;
    });
  } else {
    std::stable_sort(v.begin(), v.end(), [&](const auto& a, const auto& b) {
      return cmp(a, b) < 0;
    });
  }
}

template <typename T, typename F>
List<T> SortedCmp(const List<T>& list, F cmp, bool reverse) {
  List<T> result = Copy(list);
  SortCmp(result, cmp, reverse);
  return result;
}

template <typename T, typename F>
List<T> SortedBy(const List<T>& list, F key, bool reverse) {
  List<T> result = Copy(list);
  SortBy(result, key, reverse);
  return result;
}

// min(list, key=...) / max(list, key=...): the first element with the extreme
// key.
template <typename T, typename F>
typename List<T>::Slot MinBy(const List<T>& list, F key) {
  auto& v = list.vec();
  if (v.empty()) Fatal("ValueError", "min() iterable argument is empty");
  size_t best = 0;
  auto best_key = key(v[0]);
  for (size_t i = 1; i < v.size(); ++i) {
    auto k = key(v[i]);
    if (k < best_key) {
      best = i;
      best_key = k;
    }
  }
  return v[best];
}

template <typename T, typename F>
typename List<T>::Slot MaxBy(const List<T>& list, F key) {
  auto& v = list.vec();
  if (v.empty()) Fatal("ValueError", "max() iterable argument is empty");
  size_t best = 0;
  auto best_key = key(v[0]);
  for (size_t i = 1; i < v.size(); ++i) {
    auto k = key(v[i]);
    if (best_key < k) {
      best = i;
      best_key = k;
    }
  }
  return v[best];
}

// filter(f, list) and filter(None, list)
template <typename T, typename F>
List<T> Filter(const List<T>& list, F pred) {
  List<T> result;
  for (const auto& x : list.vec()) {
    if (Truth(pred(x))) result.vec().push_back(x);
  }
  return result;
}

template <typename T>
List<T> FilterTruthy(const List<T>& list) {
  List<T> result;
  for (const auto& x : list.vec()) {
    if (Truth(x)) result.vec().push_back(x);
  }
  return result;
}

// map(f, a, b, ...): stops at the shortest list.
template <typename F, typename T, typename... Ts>
auto MapN(F f, const List<T>& first, const List<Ts>&... rest) {
  const size_t n = std::min<size_t>({first.vec().size(), rest.vec().size()...});
  using R = std::decay_t<decltype(f(first.vec()[0], rest.vec()[0]...))>;
  List<R> result;
  result.vec().reserve(n);
  for (size_t i = 0; i < n; ++i)
    result.vec().push_back(f(first.vec()[i], rest.vec()[i]...));
  return result;
}

// functools.reduce(f, list[, initial])
template <typename Acc, typename T, typename F>
Acc Reduce(const List<T>& list, F f) {
  auto& v = list.vec();
  if (v.empty())
    Fatal("TypeError", "reduce() of empty iterable with no initial value");
  Acc acc = v[0];
  for (size_t i = 1; i < v.size(); ++i) acc = f(acc, v[i]);
  return acc;
}

template <typename Acc, typename T, typename F, typename I>
Acc Reduce(const List<T>& list, F f, const I& init) {
  Acc acc = init;
  for (const auto& x : list.vec()) acc = f(acc, x);
  return acc;
}

template <typename T>
List<T> Sorted(const List<T>& list, bool reverse) {
  List<T> result = Copy(list);
  Sort(result, reverse);
  return result;
}

template <typename T>
List<T> Reversed(const List<T>& list) {
  List<T> result = Copy(list);
  Reverse(result);
  return result;
}

template <typename T, typename U>
int64_t IndexOf(const List<T>& list, const U& x) {
  for (int64_t i = 0; i < list.size(); ++i) {
    if (list.vec()[static_cast<size_t>(i)] == x) return i;
  }
  Fatal("ValueError", Repr(x) + " is not in list");
}

template <typename T, typename U>
int64_t Count(const List<T>& list, const U& x) {
  int64_t count = 0;
  for (const auto& v : list.vec()) {
    if (v == x) ++count;
  }
  return count;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_11_LIST_METHODS_H_
