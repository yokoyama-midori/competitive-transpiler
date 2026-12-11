// Tuple element access by a runtime index.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_EXC_TUPLE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_EXC_TUPLE_H_
#include "exceptions.h"

namespace pyrt {

// t[i] for a tuple and an index known only at run time. R is the common type of
// the elements.
template <typename R, typename... Ts>
R TupleAt(const std::tuple<Ts...>& t, Idx i_) {
  int64_t i = i_;
  constexpr int64_t n = sizeof...(Ts);
  if (i < 0) i += n;
  if (i < 0 || i >= n) Fatal("IndexError", "tuple index out of range");
  R result{};
  int64_t k = 0;
  std::apply(
      [&](const auto&... xs) { ((k++ == i ? (result = R(xs), 0) : 0), ...); },
      t);
  return result;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_EXC_TUPLE_H_
