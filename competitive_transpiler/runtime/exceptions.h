// ---------------------------------------------------------------------------
// Exceptions. A Python exception is a C++ exception of type PyException: the
// name of its Python type and its args. The runtime raises them with
// Fatal(type, message); a `raise` statement raises one with the given args.

// An exception argument (args[i]): ArgV turns a value into a PolyValue. A Union
// is accepted by its member v.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_EXCEPTIONS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_EXCEPTIONS_H_
#include "prelude.h"
#include "numbers.h"
#include "to_str.h"
#include "iter_helpers.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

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

template <void (*Flush)()>
bool FlushAtExit() {
  try {
    Flush();
    return true;
  } catch (const PyException& e) {
    std::fprintf(stderr, "Exception ignored while flushing: %s: %s\n",
                 e.type.c_str(), e.Str().c_str());
    return false;
  }
}

// sys.exit must unwind through finally blocks and can be caught by user code.
[[noreturn]] inline void Exit() { throw PyException("SystemExit", {}); }

template <typename T>
[[noreturn]] void Exit(const T& code) {
  throw PyException("SystemExit", {ArgV(code)});
}

// Convert an integer SystemExit code like CPython: to C long, then to int.
// A value outside C long prints OverflowError and exits with status -1. The OS
// maps the int status to the process status (Windows keeps all 32 bits, POSIX
// keeps the low 8 bits).
[[noreturn]] inline void ExitWithInt(int64_t code) {
  if (code < static_cast<int64_t>(LONG_MIN) ||
      code > static_cast<int64_t>(LONG_MAX)) {
    std::fputs("OverflowError: Python int too large to convert to C long\n",
               stderr);
    ExitProcess(-1);
  }
  ExitProcess(static_cast<int>(code));
}

// Only an uncaught SystemExit sets the process status.
[[noreturn]] inline void ReportUncaught(const PyException& e) {
  std::fflush(stdout);
  if (e.type == "SystemExit") {
    if (e.args.empty()) ExitProcess(0);
    if (e.args.size() == 1) {
      const auto& code = e.args.front();
      if (std::holds_alternative<NoneType>(code)) ExitProcess(0);
      if (const auto* b = std::get_if<bool>(&code)) ExitProcess(*b);
      if (const auto* n = std::get_if<int64_t>(&code)) ExitWithInt(*n);
    }
    const auto text = e.Str();
    std::fwrite(text.data(), 1, text.size(), stderr);
    std::fputc('\n', stderr);
    ExitProcess(1);
  }
  const std::string message = e.Str();
  const char* type = e.type == "UnsupportedOperation"
                         ? "io.UnsupportedOperation"
                         : e.type.c_str();
  if (message.empty()) {
    std::fprintf(stderr, "%s\n", type);
  } else {
    std::fprintf(stderr, "%s: %s\n", type, message.c_str());
  }
  ExitProcess(1);
}

[[noreturn]] inline void Fatal(const char* type, const std::string& message) {
  PyException e(type, message.empty()
                          ? std::vector<PolyValue>()
                          : std::vector<PolyValue>{PolyValue(Str(message))});
  e.text = message;
  e.has_text = true;
  throw e;
}

// math domain errors (used by the math file and by Poly)
[[noreturn]] inline void DomainError() {
  Fatal("ValueError", "math domain error");
}

inline double MathPow(double x, double y) {
  if (x == 0.0 && y < 0) DomainError();
  if (x < 0 && std::isfinite(y) && y != std::floor(y)) DomainError();
  return RealPow(x, y);
}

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

// Objects of user-defined classes (std::shared_ptr; null is None).
template <typename T>
std::string ToStr(const std::shared_ptr<T>& value) {
  return value ? ObjToStr(value) : std::string("None");
}

template <typename T>
std::string Repr(const std::shared_ptr<T>& value) {
  return value ? ObjRepr(value) : std::string("None");
}

template <typename T>
bool Truth(const std::shared_ptr<T>& value) {
  return value != nullptr;
}

// obj.attr / obj.method(): None has no attributes.
template <typename T>
T& Ref(const std::shared_ptr<T>& p, const char* attr) {
  if (!p)
    Fatal("AttributeError",
          std::string("'NoneType' object has no attribute '") + attr + "'");
  return *p;
}

template <typename T>
const std::shared_ptr<T>& NotNone(const std::shared_ptr<T>& p,
                                  const char* attr) {
  if (!p)
    Fatal("AttributeError",
          std::string("'NoneType' object has no attribute '") + attr + "'");
  return p;
}

template <typename T>
T NotNone(const std::optional<T>& p, const char* attr) {
  if (!p)
    Fatal("AttributeError",
          std::string("'NoneType' object has no attribute '") + attr + "'");
  return *p;
}

// A binary operation whose operand is always None: both operands are evaluated,
// then a TypeError is raised.
template <typename A, typename B>
int64_t OperandError(const A&, const B&, const Str& message) {
  Fatal("TypeError", message);
}

// list(obj) / for x in obj, for a class with __iter__ (the class defines
// ObjIter).
template <typename T>
auto AsList(const std::shared_ptr<T>& p) -> decltype(ObjIter(p)) {
  return ObjIter(p);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_EXCEPTIONS_H_
