// ---------------------------------------------------------------------------
// set string conversion
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_REPR_SET_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_REPR_SET_H_
#include "prelude.h"
#include "set.h"
#include "to_str.h"

namespace rt {

template <typename T>
const char* FactoryName(const Set<T>*) {
  return "set";
}

template <typename T>
std::string Repr(const Set<T>& value) {
  if (value.size() == 0) return "set()";
  std::string out = "{";
  bool first = true;
  value.ForEach([&](const T& v) {
    if (!first) out += ", ";
    first = false;
    out += Repr(v);
  });
  return out + "}";
}

template <typename T>
std::string ToStr(const Set<T>& value) {
  return Repr(value);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_REPR_SET_H_
