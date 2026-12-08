// ---------------------------------------------------------------------------
// Optional values (std::optional<T>; an empty one is None)
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_28_OPTIONAL_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_28_OPTIONAL_H_
#include "00_prelude.h"
#include "17_str_methods.h"
#include "19_iterators.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

template <typename T>
std::string ToStr(const std::optional<T>& value) {
  return value ? ToStr(*value) : std::string("None");
}

template <typename T>
std::string Repr(const std::optional<T>& value) {
  return value ? Repr(*value) : std::string("None");
}

template <typename T>
bool Truth(const std::optional<T>& value) {
  return value.has_value() && Truth(*value);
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

// next(it, default) where the result type R can hold the default (None).
template <typename R, typename T, typename U>
R NextOrAs(const Iter<T>& it, const U& fallback) {
  if (it.HasNext()) return R(it.Next());
  return R(fallback);
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_28_OPTIONAL_H_
