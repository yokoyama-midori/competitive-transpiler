// Container concatenation and repetition.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_CONCAT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_CONCAT_H_
#include "int_arith.h"

namespace rt {

template <typename T>
List<T> ListAdd(const List<T>& a, const List<T>& b) {
  List<T> result;
  result.vec().reserve(a.vec().size() + b.vec().size());
  result.vec().insert(result.vec().end(), a.vec().begin(), a.vec().end());
  result.vec().insert(result.vec().end(), b.vec().begin(), b.vec().end());
  return result;
}

template <typename... A, typename... B>
auto TupleAdd(const std::tuple<A...>& a, const std::tuple<B...>& b) {
  return std::tuple_cat(a, b);
}

template <typename T>
List<T> ListMul(const List<T>& list, Idx n) {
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
List<T> ListMul(Idx n, const List<T>& list) {
  return ListMul(list, n);
}
inline Str StrMul(const Str& s, Idx n) {
  Str result;
  for (int64_t k = 0; k < n; ++k) result += s;
  return result;
}
inline Str StrMul(Idx n, const Str& s) { return StrMul(s, n); }

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_CONCAT_H_
