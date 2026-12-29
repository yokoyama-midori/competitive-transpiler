// Container comparison operators.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_COMPARISON_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_COMPARISON_H_
#include "int_arith.h"

namespace rt {

#ifndef COMPETITIVE_TRANSPILER_OMIT_LIST_EQUAL
template <typename T>
bool operator==(const List<T>& a, const List<T>& b) {
  return a.vec() == b.vec();
}
template <typename T>
bool operator!=(const List<T>& a, const List<T>& b) {
  return !(a.vec() == b.vec());
}
#endif  // COMPETITIVE_TRANSPILER_OMIT_LIST_EQUAL

#ifndef COMPETITIVE_TRANSPILER_OMIT_LIST_MIXED
// Python compares numeric elements by value, including nested bool/int grids.
template <typename T, typename U>
struct MixedNumericElements
    : std::bool_constant<IsNum<T> && IsNum<U> && !std::is_same_v<T, U>> {};
template <typename T, typename U>
struct MixedNumericElements<List<T>, List<U>> : MixedNumericElements<T, U> {};

template <typename T, typename U,
          std::enable_if_t<MixedNumericElements<T, U>::value, int> = 0>
bool operator==(const List<T>& a, const List<U>& b) {
  if (a.vec().size() != b.vec().size()) return false;
  return std::equal(
      a.vec().begin(), a.vec().end(), b.vec().begin(),
      [](const auto& x, const auto& y) {
        // Converting an integer to double can lose low bits above 2^53.
        if constexpr ((std::is_same_v<T, Int> && std::is_same_v<U, double>) ||
                      (std::is_same_v<U, Int> && std::is_same_v<T, double>)) {
          const auto equal = [](const Int& i, double d) {
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
            return CompareDouble(i, d) == 0;
#else
            return d >= -0x1p63 && d < 0x1p63 && d == std::trunc(d) &&
                   static_cast<Int>(d) == i;
#endif
          };
          if constexpr (std::is_same_v<T, Int>)
            return equal(x, y);
          else
            return equal(y, x);
        } else {
          return x == y;
        }
      });
}
template <typename T, typename U,
          std::enable_if_t<MixedNumericElements<T, U>::value, int> = 0>
bool operator!=(const List<T>& a, const List<U>& b) {
  return !(a == b);
}
#endif  // COMPETITIVE_TRANSPILER_OMIT_LIST_MIXED

#ifndef COMPETITIVE_TRANSPILER_OMIT_LIST_ORDER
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
#endif  // COMPETITIVE_TRANSPILER_OMIT_LIST_ORDER

#ifndef COMPETITIVE_TRANSPILER_OMIT_DICT_EQUAL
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
#endif  // COMPETITIVE_TRANSPILER_OMIT_DICT_EQUAL

#ifndef COMPETITIVE_TRANSPILER_OMIT_SET_COMPARE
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
#endif  // COMPETITIVE_TRANSPILER_OMIT_SET_COMPARE

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_COMPARISON_H_
