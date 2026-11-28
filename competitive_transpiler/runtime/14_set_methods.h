// ---------------------------------------------------------------------------
// set methods
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_14_SET_METHODS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_14_SET_METHODS_H_
#include "00_prelude.h"
#include "12_dict_methods.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

template <typename T>
void Add(const Set<T>& set, const typename Identity<T>::Type& value) {
  set.Add(value);
}

template <typename T>
void Discard(const Set<T>& set, const typename Identity<T>::Type& value) {
  set.Erase(value);
}

template <typename T>
void Remove(const Set<T>& set, const typename Identity<T>::Type& value) {
  if (!set.Erase(value)) RaiseKeyError(value);
}

template <typename T>
T Pop(const Set<T>& set) {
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
void Clear(const Set<T>& set) {
  set.Clear();
}

template <typename T>
Set<T> Copy(const Set<T>& set) {
  Set<T> result;
  set.ForEach([&](const T& v) { result.Add(v); });
  return result;
}

template <typename T>
void Update(const Set<T>& set, const List<T>& values) {
  for (const auto& v : values.vec()) set.Add(v);
}

template <typename T>
Set<T> Union(const Set<T>& a, const Set<T>& b) {
  Set<T> result = Copy(a);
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

// `a &= b` などの演算結果を、a のオブジェクト自体に書き戻す。
template <typename T>
void AssignFrom(const Set<T>& set, const Set<T>& result) {
  set.Clear();
  result.ForEach([&](const T& v) { set.Add(v); });
}

// `a is b`（list / dict / set の同一性）
template <typename C>
bool Same(const C& a, const C& b) {
  return a.Id() == b.Id();
}

// `list *= n`
template <typename T>
void RepeatInPlace(const List<T>& list, Idx n) {
  if (n <= 0) {
    list.vec().clear();
    return;
  }
  const std::vector<typename List<T>::Slot> copy(list.vec());
  for (int64_t k = 1; k < n; ++k) {
    list.vec().insert(list.vec().end(), copy.begin(), copy.end());
  }
}

template <typename T>
Set<T> SetOf(const List<T>& values) {
  Set<T> result;
  for (const auto& v : values.vec()) result.Add(v);
  return result;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_14_SET_METHODS_H_
