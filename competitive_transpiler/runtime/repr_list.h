// ---------------------------------------------------------------------------
// list string conversion
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_REPR_LIST_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_REPR_LIST_H_
#include "prelude.h"
#include "list.h"
#include "to_str.h"

namespace rt {

template <typename T>
const char* FactoryName(const List<T>*) {
  return "list";
}

template <typename T>
std::string Repr(const List<T>& value) {
  std::string out = "[";
  bool first = true;
  for (const auto& v : value.vec()) {
    if (!first) out += ", ";
    first = false;
    out += Repr(v);
  }
  return out + "]";
}

template <typename T>
std::string ToStr(const List<T>& value) {
  return Repr(value);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_REPR_LIST_H_
