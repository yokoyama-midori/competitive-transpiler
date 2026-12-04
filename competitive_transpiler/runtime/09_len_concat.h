// ---------------------------------------------------------------------------
// Length, concatenation, repetition, comparison, membership
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_09_LEN_CONCAT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_09_LEN_CONCAT_H_
#include "00_prelude.h"
#include "08_index_slice.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

template <typename T>
int64_t Len(const List<T>& x) {
  return x.size();
}
template <typename K, typename V>
int64_t Len(const Dict<K, V>& x) {
  return x.size();
}
template <typename T>
int64_t Len(const Set<T>& x) {
  return x.size();
}
inline int64_t Len(const Str& x) { return static_cast<int64_t>(x.size()); }
template <typename... Ts>
int64_t Len(const std::tuple<Ts...>&) {
  return static_cast<int64_t>(sizeof...(Ts));
}

template <typename T>
List<T> Add(const List<T>& a, const List<T>& b) {
  List<T> result;
  result.vec().reserve(a.vec().size() + b.vec().size());
  result.vec().insert(result.vec().end(), a.vec().begin(), a.vec().end());
  result.vec().insert(result.vec().end(), b.vec().begin(), b.vec().end());
  return result;
}

template <typename... A, typename... B>
auto Add(const std::tuple<A...>& a, const std::tuple<B...>& b) {
  return std::tuple_cat(a, b);
}

template <typename T>
List<T> Mul(const List<T>& list, Idx n) {
  List<T> result;
  if (n > 0 && !list.vec().empty() &&
      static_cast<uint64_t>(n) <= result.vec().max_size() / list.vec().size()) {
    result.vec().reserve(static_cast<size_t>(n) * list.vec().size());
  }
  for (int64_t k = 0; k < n; ++k) {
    result.vec().insert(result.vec().end(), list.vec().begin(),
                        list.vec().end());
  }
  return result;
}
template <typename T>
List<T> Mul(Idx n, const List<T>& list) {
  return Mul(list, n);
}
inline Str Mul(const Str& s, Idx n) {
  Str result;
  for (int64_t k = 0; k < n; ++k) result += s;
  return result;
}
inline Str Mul(Idx n, const Str& s) { return Mul(s, n); }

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

// `x in container`
template <typename T, typename U>
bool In(const U& x, const List<T>& list) {
  for (const auto& v : list.vec()) {
    if (v == x) return true;
  }
  return false;
}
inline bool In(const Str& x, const Str& s) {
  return s.find(x) != std::string::npos;
}
template <typename K, typename V>
bool In(const typename Identity<K>::Type& key, const Dict<K, V>& dict) {
  return dict.Find(key) != nullptr;
}
template <typename T>
bool In(const typename Identity<T>::Type& value, const Set<T>& set) {
  return set.Contains(value);
}
// `x in (a, b, c)`: the elements of a tuple used this way have the same type.
template <typename U, typename... Ts>
bool In(const U& x, const std::tuple<Ts...>& tuple) {
  return std::apply([&](const auto&... v) { return ((v == x) || ...); }, tuple);
}

// Lexicographic comparison of tuples of different lengths (std::tuple only
// compares tuples of the same length). Returns -1, 0, or 1.
template <size_t I = 0, typename... A, typename... B>
int TupleCmp(const std::tuple<A...>& a, const std::tuple<B...>& b) {
  if constexpr (I == sizeof...(A) || I == sizeof...(B)) {
    if (I == sizeof...(A)) return I == sizeof...(B) ? 0 : -1;
    return 1;
  } else {
    if (std::get<I>(a) < std::get<I>(b)) return -1;
    if (std::get<I>(b) < std::get<I>(a)) return 1;
    return TupleCmp<I + 1>(a, b);
  }
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_09_LEN_CONCAT_H_
