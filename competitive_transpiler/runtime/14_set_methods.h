// ---------------------------------------------------------------------------
// set methods
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_14_SET_METHODS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_14_SET_METHODS_H_
#include "00_prelude.h"
#include "10_iter_helpers.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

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
int64_t Len(const FrozenSet<T>& value) {
  return value.size();
}

template <typename T>
bool In(const typename Identity<T>::Type& value, const FrozenSet<T>& set) {
  return set.Contains(value);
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

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_14_SET_METHODS_H_
