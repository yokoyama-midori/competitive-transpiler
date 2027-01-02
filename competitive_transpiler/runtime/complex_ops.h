#ifndef COMPETITIVE_TRANSPILER_RUNTIME_COMPLEX_OPS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_COMPLEX_OPS_H_
#include <variant>
#include "complex.h"

namespace rt {

inline double Abs(Complex z) { return ComplexAbs(z); }

template <bool Mixed = false, typename T>
Complex ComplexFromArgs(const List<T>& args) {
  const auto& v = args.vec();
  if (v.empty()) return MakeComplex();
  if constexpr (Mixed) {
    if (v.size() == 1)
      return std::visit([](const auto& x) { return MakeComplex(x); }, v[0].v);
    if (v.size() == 2)
      return std::visit(
          [](const auto& x, const auto& y) { return MakeComplex(x, y); },
          v[0].v, v[1].v);
  } else {
    if (v.size() == 1) return MakeComplex(v[0]);
    if (v.size() == 2) return MakeComplex(v[0], v[1]);
  }
  Fatal("TypeError", "complex() takes at most 2 arguments (" +
                         std::to_string(v.size()) + " given)");
}

template <typename T, typename S>
Complex ComplexSum(const List<T>& xs, const S& start) {
  Complex result = ToComplex(start);
  for (const auto& v : xs.vec()) result = ComplexAdd(result, v);
  return result;
}

template <typename T, typename U>
bool ComplexIn(const U& x, const List<T>& xs) {
  for (const auto& v : xs.vec())
    if (ComplexEq(v, x)) return true;
  return false;
}

template <typename K, typename V, typename U>
bool ComplexIn(const U& x, const Dict<K, V>& d) {
  K key;
  return ComplexKey(x, key) && d.Find(key) != nullptr;
}
template <typename K, typename U>
bool ComplexIn(const U& x, const Set<K>& s) {
  K key;
  return ComplexKey(x, key) && s.Contains(key);
}

}  // namespace rt
#endif  // COMPETITIVE_TRANSPILER_RUNTIME_COMPLEX_OPS_H_
