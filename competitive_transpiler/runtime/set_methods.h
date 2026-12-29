// ---------------------------------------------------------------------------
// set methods
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_SET_METHODS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_SET_METHODS_H_
#include "prelude.h"
#include "iter_helpers.h"
#include "set.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

template <typename T>
void SetAdd(const Set<T>& set, const typename Identity<T>::Type& value) {
  set.Add(value);
}

template <typename T>
void Discard(const Set<T>& set, const typename Identity<T>::Type& value) {
  set.Erase(value);
}

template <typename T>
void SetRemove(const Set<T>& set, const typename Identity<T>::Type& value) {
  if (!set.Erase(value)) RaiseKeyError(value);
}

template <typename T, typename = std::enable_if_t<IsInt<T>>>
void Discard(const Set<T>& set, double value) {
  T converted;
  if (IntegralFloatKey(value, converted)) Discard(set, converted);
}

template <typename T, typename = std::enable_if_t<IsInt<T>>>
void SetRemove(const Set<T>& set, double value) {
  T converted;
  if (!IntegralFloatKey(value, converted)) RaiseKeyError(value);
  SetRemove(set, converted);
}

#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
template <typename T,
          typename = std::enable_if_t<IsInt<T> || std::is_floating_point_v<T>>>
void SetAdd(const Set<T>& set, Complex value) {
  T converted;
  if (!ComplexKey(value, converted))
    Fatal("TypeError", std::is_floating_point_v<T>
                           ? "complex key for a float-keyed set"
                           : "complex key for an integer-keyed set");
  SetAdd(set, converted);
}

template <typename T,
          typename = std::enable_if_t<IsInt<T> || std::is_floating_point_v<T>>>
void Discard(const Set<T>& set, Complex value) {
  T converted;
  if (ComplexKey(value, converted)) Discard(set, converted);
}

template <typename T,
          typename = std::enable_if_t<IsInt<T> || std::is_floating_point_v<T>>>
void SetRemove(const Set<T>& set, Complex value) {
  T converted;
  if (!ComplexKey(value, converted)) RaiseKeyError(value);
  SetRemove(set, converted);
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
template <typename Probe,
          typename = std::enable_if_t<std::is_same_v<std::decay_t<Probe>, Int>>>
void SetAdd(const Set<Complex>& set, const Probe& value) {
  Complex converted;
  if (!ComplexKey(value, converted))
    Fatal("TypeError", "int key for a complex-keyed set");
  SetAdd(set, converted);
}

template <typename Probe,
          typename = std::enable_if_t<std::is_same_v<std::decay_t<Probe>, Int>>>
void Discard(const Set<Complex>& set, const Probe& value) {
  Complex converted;
  if (ComplexKey(value, converted)) Discard(set, converted);
}

template <typename Probe,
          typename = std::enable_if_t<std::is_same_v<std::decay_t<Probe>, Int>>>
void SetRemove(const Set<Complex>& set, const Probe& value) {
  Complex converted;
  if (!ComplexKey(value, converted)) RaiseKeyError(value);
  SetRemove(set, converted);
}
#endif
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS

// An Optional value whose None state cannot be an element of the set is
// simply absent, matching Python for a set of non-Optional elements.
template <typename T, typename U,
          typename = std::enable_if_t<!OptionalTraits<T>::is_optional>>
void Discard(const Set<T>& set, const std::optional<U>& value) {
  if (value) Discard(set, *value);
}

template <typename T, typename U,
          typename = std::enable_if_t<!OptionalTraits<T>::is_optional>>
void SetRemove(const Set<T>& set, const std::optional<U>& value) {
  if (!value) RaiseKeyError(value);
  SetRemove(set, *value);
}

template <typename T>
T SetPop(const Set<T>& set) {
  if (set.size() == 0) Fatal("KeyError", "'pop from an empty set'");
  bool found = false;
  T first{};
  set.ForEach([&](const T& v) {
    if (!found) first = v;
    found = true;
  });
  set.Erase(first);
  return first;
}

template <typename T>
void SetClear(const Set<T>& set) {
  set.Clear();
}

template <typename T>
Set<T> SetCopy(const Set<T>& set) {
  Set<T> result;
  set.ForEach([&](const T& v) { result.Add(v); });
  return result;
}

template <typename T>
void SetUpdate(const Set<T>& set, const List<T>& values) {
  for (const auto& v : values.vec()) set.Add(v);
}

template <typename T>
Set<T> Union(const Set<T>& a, const Set<T>& b) {
  Set<T> result = SetCopy(a);
  b.ForEach([&](const T& v) { result.Add(v); });
  return result;
}

template <typename T>
Set<T> Intersection(const Set<T>& a, const Set<T>& b) {
  Set<T> result;
  a.ForEach([&](const T& v) {
    if (b.Contains(v)) result.Add(v);
  });
  return result;
}

template <typename T>
Set<T> Difference(const Set<T>& a, const Set<T>& b) {
  Set<T> result;
  a.ForEach([&](const T& v) {
    if (!b.Contains(v)) result.Add(v);
  });
  return result;
}

template <typename T>
Set<T> SymmetricDifference(const Set<T>& a, const Set<T>& b) {
  Set<T> result = Difference(a, b);
  b.ForEach([&](const T& v) {
    if (!a.Contains(v)) result.Add(v);
  });
  return result;
}

// Write the result of `a &= b` etc. back into a's object.
template <typename T>
void AssignFrom(const Set<T>& set, const Set<T>& result) {
  set.Clear();
  result.ForEach([&](const T& v) { set.Add(v); });
}

template <typename T>
Set<T> SetOf(const List<T>& values) {
  Set<T> result;
  for (const auto& v : values.vec()) result.Add(v);
  return result;
}

// frozenset: an immutable, hashable set.
template <typename T>
class FrozenSet {
 public:
  FrozenSet() = default;
  explicit FrozenSet(Set<T> set) : set_(std::move(set)) {}

  int64_t size() const { return set_.size(); }
  bool Contains(const T& value) const { return set_.Contains(value); }
  template <typename F>
  void ForEach(F f) const {
    set_.ForEach(f);
  }
  const Set<T>& set() const { return set_; }

 private:
  Set<T> set_;
};

template <typename T>
FrozenSet<T> FrozenSetOf(const List<T>& values) {
  Set<T> set;
  for (const auto& v : values.vec()) set.Add(v);
  return FrozenSet<T>(set);
}

template <typename T>
bool operator==(const FrozenSet<T>& a, const FrozenSet<T>& b) {
  return a.set() == b.set();
}
template <typename T>
bool operator!=(const FrozenSet<T>& a, const FrozenSet<T>& b) {
  return !(a == b);
}
template <typename T>
bool operator==(const FrozenSet<T>& a, const Set<T>& b) {
  return a.set() == b;
}
template <typename T>
bool operator==(const Set<T>& a, const FrozenSet<T>& b) {
  return a == b.set();
}
template <typename T>
bool operator!=(const FrozenSet<T>& a, const Set<T>& b) {
  return !(a == b);
}
template <typename T>
bool operator!=(const Set<T>& a, const FrozenSet<T>& b) {
  return !(a == b);
}
template <typename T>
bool operator<(const FrozenSet<T>& a, const FrozenSet<T>& b) {
  return a.set() < b.set();
}
template <typename T>
bool operator<=(const FrozenSet<T>& a, const FrozenSet<T>& b) {
  return a.set() <= b.set();
}
template <typename T>
bool operator>(const FrozenSet<T>& a, const FrozenSet<T>& b) {
  return b.set() < a.set();
}
template <typename T>
bool operator>=(const FrozenSet<T>& a, const FrozenSet<T>& b) {
  return b.set() <= a.set();
}

template <typename T>
int64_t FrozenSetLen(const FrozenSet<T>& value) {
  return value.size();
}

template <typename T>
bool FrozenSetIn(const typename Identity<T>::Type& value,
                 const FrozenSet<T>& set) {
  return set.Contains(value);
}

template <typename T, typename = std::enable_if_t<IsInt<T>>>
bool FrozenSetIn(double value, const FrozenSet<T>& set) {
  T converted;
  return IntegralFloatKey(value, converted) && set.Contains(converted);
}

#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
template <typename T,
          typename = std::enable_if_t<IsInt<T> || std::is_floating_point_v<T>>>
bool FrozenSetIn(Complex value, const FrozenSet<T>& set) {
  T converted;
  return ComplexKey(value, converted) && set.Contains(converted);
}
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS

template <typename T, typename U,
          typename = std::enable_if_t<!OptionalTraits<T>::is_optional>>
bool FrozenSetIn(const std::optional<U>& value, const FrozenSet<T>& set) {
  return value && FrozenSetIn(*value, set);
}

template <typename T>
List<T> AsList(const FrozenSet<T>& set) {
  List<T> result;
  result.vec().reserve(static_cast<size_t>(set.size()));
  set.ForEach([&](const T& v) { result.vec().push_back(v); });
  return result;
}

template <typename T>
struct Hasher<FrozenSet<T>> {
  size_t operator()(const FrozenSet<T>& value) const {
    size_t h = 0;
    value.ForEach([&](const T& v) { h ^= Hasher<T>()(v); });
    return h;
  }
};

template <typename T>
std::string Repr(const FrozenSet<T>& value) {
  if (value.size() == 0) return "frozenset()";
  std::string out = "frozenset({";
  bool first = true;
  value.ForEach([&](const T& v) {
    if (!first) out += ", ";
    first = false;
    out += Repr(v);
  });
  return out + "})";
}

template <typename T>
std::string ToStr(const FrozenSet<T>& value) {
  return Repr(value);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_SET_METHODS_H_
