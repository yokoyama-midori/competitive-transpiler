// ---------------------------------------------------------------------------
// Truthiness
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_TRUTH_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_TRUTH_H_
#include "prelude.h"
#include "numbers.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

inline bool Truth(int64_t x) { return x != 0; }
inline bool Truth(double x) { return x != 0.0; }
#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
inline bool Truth(Complex x) { return x != Complex{}; }
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
inline bool Truth(bool x) { return x; }
inline bool Truth(const Bool8& x) { return static_cast<bool>(x); }
inline bool Truth(const std::string& x) { return !x.empty(); }
inline bool Truth(const NoneType&) { return false; }
// Objects of user-defined classes: None (null) is false; a class with __bool__
// or __len__ defines an ADL Truth overload.
template <typename T>
bool Truth(const std::shared_ptr<T>& value);
template <typename T>
bool Truth(const List<T>& x) {
  return x.size() > 0;
}
template <typename K, typename V>
bool Truth(const Dict<K, V>& x) {
  return x.size() > 0;
}
template <typename T>
bool Truth(const Set<T>& x) {
  return x.size() > 0;
}
template <typename... Ts>
bool Truth(const std::tuple<Ts...>&) {
  return sizeof...(Ts) > 0;
}
template <typename T>
bool Truth(const std::optional<T>& value) {
  return value.has_value() && Truth(*value);
}

// Python's `a and b` / `a or b`: the result is one of the operands.
template <typename T, typename F>
T And(T a, F rest) {
  return Truth(a) ? rest() : a;
}
template <typename T, typename F>
T Or(T a, F rest) {
  return Truth(a) ? a : rest();
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_TRUTH_H_
