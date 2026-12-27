// ---------------------------------------------------------------------------
// Exceptions. A Python exception is a C++ exception of type PyException: the
// name of its Python type and its message. The runtime raises them with
// Fatal(type, message); a missing dict key is a KeyError whose message is
// repr(key).
//
// Programs that do not use exception arguments, user-defined exception
// objects, or catch and raise exceptions only need this lightweight value.
// exception_detail.h replaces it with the full exception value and argument
// helpers when needed.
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

#ifndef COMPETITIVE_TRANSPILER_EXCEPTION_DETAIL
struct PyException {
  std::string type;
  std::string text;  // the formatted str(e) of a runtime exception

  std::string Str() const { return text; }
};

// KeyError without exception arguments: its message is repr(key). With
// --bigint, an Int key is converted like the full exception args, including
// OverflowError for a value that does not fit an index.
template <typename K>
std::string KeyErrorText(const K& key) {
  if constexpr (std::is_same_v<K, Int>) {
    return ToStr(IdxOf(key));
  } else {
    return Repr(key);
  }
}
template <typename T>
std::string KeyErrorText(const std::optional<T>& key) {
  return key ? KeyErrorText(*key) : "None";
}

[[noreturn]] inline void Fatal(const char* type, const std::string& message) {
  throw PyException{type, message};
}

// KeyError for a missing key.
template <typename K>
[[noreturn]] void RaiseKeyError(const K& key) {
  throw PyException{"KeyError", KeyErrorText(key)};
}
#endif  // !COMPETITIVE_TRANSPILER_EXCEPTION_DETAIL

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

[[noreturn]] inline void ReportUncaught(const PyException& e) {
  std::fflush(stdout);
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

// math domain errors (used by the math file and by Poly)
[[noreturn]] inline void DomainError() {
  Fatal("ValueError", "math domain error");
}

inline double MathPow(double x, double y) {
  if (x == 0.0 && y < 0) DomainError();
  if (x < 0 && std::isfinite(y) && y != std::floor(y)) DomainError();
  return RealPow(x, y);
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
