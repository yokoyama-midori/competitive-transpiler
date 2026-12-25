// ---------------------------------------------------------------------------
// tuple string conversion
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_REPR_TUPLE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_REPR_TUPLE_H_
#include "prelude.h"
#include "to_str.h"

namespace rt {

// Nested std::tuples need this overload visible before TupleRepr is defined.
template <typename... Ts>
std::string Repr(const std::tuple<Ts...>& value);

template <typename Tuple, size_t... I>
std::string TupleRepr(const Tuple& value, std::index_sequence<I...>) {
  std::string out = "(";
  bool first = true;
  ((out += (first ? "" : ", "), first = false, out += Repr(std::get<I>(value))),
   ...);
  if (sizeof...(I) == 1) out += ",";
  return out + ")";
}

template <typename... Ts>
std::string Repr(const std::tuple<Ts...>& value) {
  return TupleRepr(value, std::index_sequence_for<Ts...>());
}

template <typename... Ts>
std::string ToStr(const std::tuple<Ts...>& value) {
  return Repr(value);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_REPR_TUPLE_H_
