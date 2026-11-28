// ---------------------------------------------------------------------------
// Truthiness
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_05_TRUTH_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_05_TRUTH_H_
#include "00_prelude.h"
#include "04_numbers.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

template <typename T>
bool Truth(const std::optional<T>& value);  // defined with the Optional support
inline bool Truth(int64_t x) { return x != 0; }
inline bool Truth(double x) { return x != 0.0; }
inline bool Truth(bool x) { return x; }
inline bool Truth(const Bool8& x) { return static_cast<bool>(x); }
inline bool Truth(const std::string& x) { return !x.empty(); }
inline bool Truth(const NoneType&) { return false; }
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

// Python's `a and b` / `a or b`: the result is one of the operands.
template <typename T, typename F>
T And(T a, F rest) {
  return Truth(a) ? rest() : a;
}
template <typename T, typename F>
T Or(T a, F rest) {
  return Truth(a) ? a : rest();
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_05_TRUTH_H_
