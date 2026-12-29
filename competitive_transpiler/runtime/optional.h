// ---------------------------------------------------------------------------
// Optional values (std::optional<T>; an empty one is None)
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_OPTIONAL_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_OPTIONAL_H_
#include "prelude.h"
#include "str_methods.h"
#include "iterators.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

template <typename T>
std::string ToStr(const std::optional<T>& value) {
  return value ? ToStr(*value) : std::string("None");
}

template <typename T>
std::string Repr(const std::optional<T>& value) {
  return value ? Repr(*value) : std::string("None");
}

template <typename T>
bool operator==(const std::optional<T>& a, const NoneType&) {
  return !a.has_value();
}
template <typename T>
bool operator==(const NoneType&, const std::optional<T>& a) {
  return !a.has_value();
}
template <typename T>
bool operator!=(const std::optional<T>& a, const NoneType&) {
  return a.has_value();
}
template <typename T>
bool operator!=(const NoneType&, const std::optional<T>& a) {
  return a.has_value();
}

// Takes the value out of an Optional; None raises the given exception.
template <typename T>
T Unwrap(const std::optional<T>& value, const Str& exception,
         const Str& message) {
  if (!value) Fatal(exception.c_str(), message);
  return *value;
}

template <typename T>
const T& Unwrap(const T& value, const Str&, const Str&) {
  return value;
}

// Takes a mutable reference out of an Optional (for in-place operations).
template <typename T>
T& UnwrapRef(std::optional<T>& value, const Str& exception,
             const Str& message) {
  if (!value) Fatal(exception.c_str(), message);
  return *value;
}

template <typename T>
bool IsNone(const std::optional<T>& value) {
  return !value.has_value();
}
template <typename T>
bool IsNone(const T&) {
  return false;
}

template <typename T>
T Val(const std::optional<T>& value) {
  return *value;
}
template <typename T>
const T& Val(const T& value) {
  return value;
}

template <typename A, typename B>
void CheckBin(const A& a, const B& b, const Str& op, const Str& type_a,
              const Str& type_b) {
  if (IsNone(a) || IsNone(b)) {
    Fatal("TypeError", std::string("unsupported operand type(s) for ") + op +
                           ": '" + (IsNone(a) ? "NoneType" : type_a) +
                           "' and '" + (IsNone(b) ? "NoneType" : type_b) + "'");
  }
}

template <typename A, typename B>
void CheckCmp(const A& a, const B& b, const Str& op, const Str& type_a,
              const Str& type_b) {
  if (IsNone(a) || IsNone(b)) {
    Fatal("TypeError", std::string("'") + op +
                           "' not supported between instances of '" +
                           (IsNone(a) ? "NoneType" : type_a) + "' and '" +
                           (IsNone(b) ? "NoneType" : type_b) + "'");
  }
}

// A list of Optional values as a list of values (None raises TypeError).
template <typename T>
List<T> UnwrapList(const List<std::optional<T>>& list) {
  List<T> result;
  result.vec().reserve(list.vec().size());
  for (const auto& x : list.vec()) {
    if (!x)
      Fatal("TypeError", "sequence item: expected a value, NoneType found");
    result.vec().push_back(*x);
  }
  return result;
}

template <typename T>
const List<T>& UnwrapList(const List<T>& list) {
  return list;
}

// dict.get(key): None if the key is missing. R is the Optional result type.
template <typename R, typename K, typename V>
R GetOpt(const Dict<K, V>& dict, const typename Identity<K>::Type& key) {
  auto* entry = dict.Find(key);
  return entry == nullptr ? R() : R(entry->second);
}

template <typename R, typename K, typename V,
          typename = std::enable_if_t<IsInt<K>>>
R GetOpt(const Dict<K, V>& dict, double key) {
  K converted;
  return IntegralFloatKey(key, converted) ? GetOpt<R>(dict, converted) : R();
}

#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
// A complex key matches a plain numeric key only through its real part when
// the imaginary part is zero (1+0j matches 1), as in CPython.
template <typename R, typename K, typename V,
          typename = std::enable_if_t<IsInt<K> || std::is_floating_point_v<K>>>
R GetOpt(const Dict<K, V>& dict, Complex key) {
  K converted;
  return ComplexKey(key, converted) ? GetOpt<R>(dict, converted) : R();
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
// The reverse: an int key into a complex-keyed dict.
template <typename R, typename V, typename Probe,
          typename = std::enable_if_t<std::is_same_v<std::decay_t<Probe>, Int>>>
R GetOpt(const Dict<Complex, V>& dict, const Probe& key) {
  Complex converted;
  return ComplexKey(key, converted) ? GetOpt<R>(dict, converted) : R();
}
#endif
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS

template <typename R, typename K, typename V, typename U,
          typename = std::enable_if_t<!OptionalTraits<K>::is_optional>>
R GetOpt(const Dict<K, V>& dict, const std::optional<U>& key) {
  if (!key) return R();
  return GetOpt<R>(dict, *key);
}

// next(it, default) where the result type R can hold the default (None).
template <typename R, typename T, typename U>
R NextOrAs(const Iter<T>& it, const U& fallback) {
  if (it.HasNext()) return R(it.Next());
  return R(fallback);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_OPTIONAL_H_
