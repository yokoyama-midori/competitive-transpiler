// Container concatenation and repetition.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_09C_CONCAT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_09C_CONCAT_H_
#include "03_int_arith.h"

namespace pyrt {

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
ValueList<T> Mul(const ValueList<T>& list, Idx n) {
  ValueList<T> result;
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
template <typename T>
ValueList<T> Mul(Idx n, const ValueList<T>& list) {
  return Mul(list, n);
}
inline Str Mul(const Str& s, Idx n) {
  Str result;
  for (int64_t k = 0; k < n; ++k) result += s;
  return result;
}
inline Str Mul(Idx n, const Str& s) { return Mul(s, n); }

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_09C_CONCAT_H_
