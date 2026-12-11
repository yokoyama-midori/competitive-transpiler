// Raising user-defined exception objects and their str/repr.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_EXC_OBJECT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_EXC_OBJECT_H_
#include "exceptions.h"

namespace pyrt {

// Raising an object of a user-defined exception class: its args and its __str__
// travel with the exception.
template <typename T>
PyException ExcFromObject(const char* name, const std::shared_ptr<T>& obj) {
  PyException e(name, {});
  for (const auto& a : obj->args.vec())
    e.args.push_back(ArgV(a));  // obj->args is a VTuple<Poly>
  e.object = obj;
  e.str_fn = [obj]() { return ObjToStr(obj); };
  return e;
}

// The default str() and repr() of an exception object: from its args.
template <typename Tuple>
std::string ExcArgsStr(const Tuple& args) {
  PyException e("", {});
  for (const auto& a : args.vec()) e.args.push_back(ArgV(a));
  return e.Str();
}
template <typename Tuple>
std::string ExcArgsRepr(const char* name, const Tuple& args) {
  std::string out = std::string(name) + "(";
  for (size_t i = 0; i < args.vec().size(); ++i)
    out += (i ? ", " : "") + ArgRepr(ArgV(args.vec()[i]));
  return out + ")";
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_EXC_OBJECT_H_
