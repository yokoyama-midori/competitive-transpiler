// Container comparison operators.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_09A_COMPARISON_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_09A_COMPARISON_H_
#include "03_int_arith.h"

namespace pyrt {

template <typename T>
bool operator==(const List<T>& a, const List<T>& b) {
  return a.vec() == b.vec();
}
template <typename T>
bool operator!=(const List<T>& a, const List<T>& b) {
  return !(a.vec() == b.vec());
}
template <typename T>
bool operator<(const List<T>& a, const List<T>& b) {
  return a.vec() < b.vec();
}
template <typename T>
bool operator<=(const List<T>& a, const List<T>& b) {
  return !(b.vec() < a.vec());
}
template <typename T>
bool operator>(const List<T>& a, const List<T>& b) {
  return b.vec() < a.vec();
}
template <typename T>
bool operator>=(const List<T>& a, const List<T>& b) {
  return !(a.vec() < b.vec());
}

template <typename K, typename V>
bool operator==(const Dict<K, V>& a, const Dict<K, V>& b) {
  if (a.size() != b.size()) return false;
  bool equal = true;
  a.ForEach([&](const typename Dict<K, V>::Entry& e) {
    auto* other = b.Find(e.first);
    if (other == nullptr || !(other->second == e.second)) equal = false;
  });
  return equal;
}
template <typename K, typename V>
bool operator!=(const Dict<K, V>& a, const Dict<K, V>& b) {
  return !(a == b);
}

template <typename T>
bool IsSubset(const Set<T>& a, const Set<T>& b) {
  if (a.size() > b.size()) return false;
  bool subset = true;
  a.ForEach([&](const T& v) {
    if (!b.Contains(v)) subset = false;
  });
  return subset;
}
template <typename T>
bool operator==(const Set<T>& a, const Set<T>& b) {
  return a.size() == b.size() && IsSubset(a, b);
}
template <typename T>
bool operator!=(const Set<T>& a, const Set<T>& b) {
  return !(a == b);
}
template <typename T>
bool operator<=(const Set<T>& a, const Set<T>& b) {
  return IsSubset(a, b);
}
template <typename T>
bool operator<(const Set<T>& a, const Set<T>& b) {
  return a.size() < b.size() && IsSubset(a, b);
}
template <typename T>
bool operator>=(const Set<T>& a, const Set<T>& b) {
  return IsSubset(b, a);
}
template <typename T>
bool operator>(const Set<T>& a, const Set<T>& b) {
  return b.size() < a.size() && IsSubset(b, a);
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_09A_COMPARISON_H_
