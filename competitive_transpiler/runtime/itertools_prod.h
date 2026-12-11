// itertools.product
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_PROD_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_PROD_H_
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

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_PROD_H_
