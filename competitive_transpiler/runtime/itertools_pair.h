// itertools.pairwise / zip_longest / compress
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_PAIR_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_PAIR_H_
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

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_PAIR_H_
