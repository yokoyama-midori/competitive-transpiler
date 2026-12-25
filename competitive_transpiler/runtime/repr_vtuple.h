// ---------------------------------------------------------------------------
// variable-length tuple string conversion
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_REPR_VTUPLE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_REPR_VTUPLE_H_
#include "prelude.h"
#include "to_str.h"

namespace rt {

template <typename T>
std::string Repr(const VTuple<T>& t) {
  std::string out = "(";
  bool first = true;
  for (const auto& item : t.vec()) {
    if (!first) out += ", ";
    first = false;
    out += Repr(item);
  }
  if (t.size() == 1) out += ",";
  return out + ")";
}

template <typename T>
std::string ToStr(const VTuple<T>& t) {
  return Repr(t);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_REPR_VTUPLE_H_
