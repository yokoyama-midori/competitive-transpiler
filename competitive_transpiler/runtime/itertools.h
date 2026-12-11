// itertools (iterable conversion and hashing helpers)
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_H_
#include "prelude.h"
#include "numeric_misc.h"
#include "concat.h"
#include "set_methods.h"
#include "range.h"
#include "vtuple.h"
#include "dict.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

// Iterating helper: a list stays as it is; other iterables are converted.
template <typename T>
List<T> IterList(const List<T>& list) {
  return list;
}

template <typename X>
auto IterList(const X& x) {
  if constexpr (IsNum<X>) {
    const char* type = std::is_same_v<X, bool>       ? "bool"
                       : std::is_floating_point_v<X> ? "float"
                                                     : "int";
    Fatal("TypeError", Str("'") + type + "' object is not iterable");
    return List<X>();
  } else {
    return AsList(x);
  }
}

// hash(x): like CPython for integers (modulo 2**61 - 1, and -1 becomes -2).
// Other types hash consistently within a run, but not to CPython's values.
template <typename T>
int64_t HashOf(const T& x) {
  if constexpr (std::is_integral_v<T>) {
    constexpr int64_t kModulus = (int64_t{1} << 61) - 1;
    const int64_t v = static_cast<int64_t>(x);
    int64_t h = v < 0 ? -((-(v + 1) + 1) % kModulus) : v % kModulus;
    return h == -1 ? -2 : h;
  } else {
    return static_cast<int64_t>(Hasher<T>()(x));
  }
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_H_
