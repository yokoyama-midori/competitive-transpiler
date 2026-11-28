// ---------------------------------------------------------------------------
// list.remove, list.index(x, start, stop), dict.popitem, set updates, ...
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_35_MISC_METHODS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_35_MISC_METHODS_H_
#include "00_prelude.h"
#include "32_exceptions.h"
#include "34_str_methods2.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

template <typename T, typename U>
void ListRemove(const List<T>& list, const U& x) {
  auto& v = list.vec();
  for (auto it = v.begin(); it != v.end(); ++it) {
    if (*it == x) {
      v.erase(it);
      return;
    }
  }
  Fatal("ValueError", "list.remove(x): x not in list");
}

template <typename T, typename U>
int64_t IndexRange(const List<T>& list, const U& x, OptInt start, OptInt stop) {
  const auto& v = list.vec();
  int64_t st, en;
  ClampRange(static_cast<int64_t>(v.size()), start, stop, &st, &en);
  for (int64_t i = st; i < en; ++i) {
    if (v[static_cast<size_t>(i)] == x) return i;
  }
  Fatal("ValueError", Repr(x) + " is not in list");
}

template <typename K, typename V>
std::tuple<K, V> PopItem(const Dict<K, V>& d) {
  const auto* e = d.LastEntry();
  if (e == nullptr) Fatal("KeyError", "'popitem(): dictionary is empty'");
  std::tuple<K, V> result(e->first, e->second);
  d.Erase(std::get<0>(result));
  return result;
}

template <typename T>
void DifferenceUpdate(const Set<T>& a, const Set<T>& b) {
  const auto items = AsList(b);
  for (const auto& x : items.vec()) a.Erase(x);
}

template <typename T>
void IntersectionUpdate(const Set<T>& a, const Set<T>& b) {
  const auto items = AsList(a);
  for (const auto& x : items.vec()) {
    if (!b.Contains(x)) a.Erase(x);
  }
}

template <typename T>
void SymmetricDifferenceUpdate(const Set<T>& a, const Set<T>& b) {
  const auto items = AsList(b);
  for (const auto& x : items.vec()) {
    if (a.Contains(x)) {
      a.Erase(x);
    } else {
      a.Add(x);
    }
  }
}

template <typename T>
bool IsDisjoint(const Set<T>& a, const Set<T>& b) {
  const auto items = AsList(a);
  for (const auto& x : items.vec()) {
    if (b.Contains(x)) return false;
  }
  return true;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_35_MISC_METHODS_H_
