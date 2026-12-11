// itertools.permutations / combinations
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_COMB_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_COMB_H_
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

namespace pyrt {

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

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_COMB_H_
