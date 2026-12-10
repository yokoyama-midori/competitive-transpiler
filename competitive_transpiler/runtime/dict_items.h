// ---------------------------------------------------------------------------
// dict keys(), values(), and items() views
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_DICT_ITEMS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_DICT_ITEMS_H_
#include "prelude.h"
#include "list.h"
#include "dict.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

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
}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_DICT_ITEMS_H_
