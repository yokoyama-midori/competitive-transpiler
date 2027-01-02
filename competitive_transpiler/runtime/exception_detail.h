// ---------------------------------------------------------------------------
// Full exception values and argument handling. The lightweight exceptions.h
// provides Fatal and the uncaught display for errors raised by the runtime;
// this file replaces PyException and those helpers when generated code uses
// exception arguments, user-defined exception objects, or catches and raises
// exceptions.
//
// An exception argument (args[i]): ArgV turns a value into a PolyValue. A Union
// is accepted by its member v.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_EXCEPTION_DETAIL_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_EXCEPTION_DETAIL_H_
#include <functional>
#include <variant>
#define COMPETITIVE_TRANSPILER_EXCEPTION_DETAIL 1
#include "prelude.h"
#include "numbers.h"
#include "to_str.h"
#include "float_str.h"
#include "iter_helpers.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

// The value kinds of the arguments of an exception. The exceptions keep their
// args as these (so that they do not need the Union).
using PolyValue = std::variant<NoneType, bool, int64_t, double, Str>;

inline PolyValue ArgV(NoneType) { return NoneType{}; }
inline PolyValue ArgV(bool x) { return x; }
inline PolyValue ArgV(int64_t x) { return x; }
inline PolyValue ArgV(double x) { return x; }
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline PolyValue ArgV(const Int& x) {
  return IdxOf(x);
}  // integers beyond 64 bits raise OverflowError
#endif
inline PolyValue ArgV(const Str& s) { return s; }
inline PolyValue ArgV(const char* s) { return Str(s); }
inline PolyValue ArgV(const Bool8& x) { return static_cast<bool>(x); }
template <typename T, typename = std::enable_if_t<std::is_integral_v<T> &&
                                                  !std::is_same_v<T, bool> &&
                                                  !std::is_same_v<T, int64_t>>>
PolyValue ArgV(T x) {
  return static_cast<int64_t>(x);
}
// A Union (it holds a variant in its member v): the value of its arm, if it is
// a bool, int, float or str.
template <typename P>
auto ArgV(const P& p) -> decltype(p.v.index(), PolyValue()) {
  return std::visit(
      [](const auto& x) -> PolyValue {
        using T = std::decay_t<decltype(x)>;
        if constexpr (std::is_arithmetic_v<T> || std::is_same_v<T, Int> ||
                      std::is_same_v<T, Str>) {
          return ArgV(x);
        } else {
          Fatal("TypeError",
                "an exception argument must be a number, a string or None");
        }
      },
      p.v);
}

// An optional (None, or a value): None, or the value of its arm.
template <typename P>
auto ArgV(const std::optional<P>& o) -> decltype(ArgV(*o)) {
  if (!o.has_value()) return NoneType{};
  return ArgV(*o);
}

template <typename K, typename = void>
struct HasArgV : std::false_type {};
template <typename K>
struct HasArgV<K, std::void_t<decltype(ArgV(std::declval<const K&>()))>>
    : std::true_type {};

inline std::string ArgToStr(const PolyValue& v) {
  switch (v.index()) {
    case 0:
      return "None";
    case 1:
      return std::get<bool>(v) ? "True" : "False";
    case 2:
      return ToStr(std::get<int64_t>(v));
    case 3:
      return ToStr(std::get<double>(v));
    default:
      return std::get<Str>(v);
  }
}
inline std::string ArgRepr(const PolyValue& v) {
  return v.index() == 4 ? Repr(std::get<Str>(v)) : ArgToStr(v);
}

// OSError and its subclasses (from the builtin hierarchy) format their
// two-argument message as "[Errno <errno>] <message>".
inline bool IsOSErrorType(const std::string& type) {
  return type == "OSError" || type == "UnsupportedOperation" ||
         type == "FileNotFoundError" || type == "PermissionError" ||
         type == "IsADirectoryError" || type == "NotADirectoryError" ||
         type == "FileExistsError" || type == "InterruptedError" ||
         type == "ConnectionError" || type == "BrokenPipeError";
}

struct PyException {
  std::string type;
  std::vector<PolyValue> args;
  std::string text;  // str(e) of an exception raised inside the runtime (its
                     // message is already formatted)
  bool has_text = false;
  std::shared_ptr<void> object;  // the object of a user-defined exception class
  std::function<std::string()>
      str_fn;  // str(e) of such an object (its __str__)

  PyException() = default;
  PyException(std::string t, std::vector<PolyValue> a)
      : type(std::move(t)), args(std::move(a)) {}

  // str(e): the message for one argument, the tuple of the arguments for
  // several, "" for none.
  std::string Str() const {
    if (str_fn) return str_fn();
    if (has_text) return text;
    if (args.size() == 2 && IsOSErrorType(type))
      return "[Errno " + ArgToStr(args[0]) + "] " + ArgToStr(args[1]);
    if (args.empty()) return "";
    if (args.size() == 1)
      return type == "KeyError" ? ArgRepr(args[0]) : ArgToStr(args[0]);
    std::string out = "(";
    for (size_t i = 0; i < args.size(); ++i)
      out += (i ? ", " : "") + ArgRepr(args[i]);
    return out + ")";
  }
};

[[noreturn]] inline void Fatal(const char* type, const std::string& message) {
  PyException e(type, message.empty()
                          ? std::vector<PolyValue>()
                          : std::vector<PolyValue>{PolyValue(Str(message))});
  e.text = message;
  e.has_text = true;
  throw e;
}

// KeyError for a missing key: the exception's args are (key,), and str(e) is
// repr(key).
template <typename K>
[[noreturn]] void RaiseKeyError(const K& key) {
  PyException e("KeyError", {});
  if constexpr (HasArgV<K>::value) {
    e.args = {ArgV(key)};
  } else {  // a key that is not a Poly value (a tuple, ...): only the message
            // is kept
    e.args = {PolyValue(Str(Repr(key)))};
    e.text = Repr(key);
    e.has_text = true;
  }
  throw e;
}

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

inline std::string ToStr(const PyException& e) { return e.Str(); }
inline std::string Repr(const PyException& e) {
  std::string out = e.type + "(";
  for (size_t i = 0; i < e.args.size(); ++i)
    out += (i ? ", " : "") + ArgRepr(e.args[i]);
  return out + ")";
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_EXCEPTION_DETAIL_H_
