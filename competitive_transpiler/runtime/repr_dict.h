// ---------------------------------------------------------------------------
// dict string conversion
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_REPR_DICT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_REPR_DICT_H_
#include "prelude.h"
#include "dict.h"
#include "to_str.h"

namespace rt {

template <typename K, typename V>
const char* FactoryName(const Dict<K, V>*) {
  return "dict";
}

template <typename K, typename V>
std::string Repr(const Dict<K, V>& value) {
  std::vector<const typename Dict<K, V>::Entry*> entries;
  value.ForEach(
      [&](const typename Dict<K, V>::Entry& e) { entries.push_back(&e); });
  if constexpr (std::is_same_v<V, Int>) {
    if (value.Mode() == 2) {  // Counter: most common first
      std::stable_sort(
          entries.begin(), entries.end(),
          [](const auto* a, const auto* b) { return a->second > b->second; });
      if (entries.empty()) return "Counter()";
    }
  }
  std::string out = "{";
  bool first = true;
  for (const auto* e : entries) {
    if (!first) out += ", ";
    first = false;
    out += Repr(e->first) + ": " + Repr(e->second);
  }
  out += "}";
  if (value.Mode() == 1) {
    return std::string("defaultdict(<class '") +
           FactoryName(static_cast<const V*>(nullptr)) + "'>, " + out + ")";
  }
  if (value.Mode() == 2) return "Counter(" + out + ")";
  return out;
}

template <typename K, typename V>
std::string ToStr(const Dict<K, V>& value) {
  return Repr(value);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_REPR_DICT_H_
