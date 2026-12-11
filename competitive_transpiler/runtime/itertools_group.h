// itertools.groupby
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_GROUP_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_GROUP_H_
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

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_GROUP_H_
