// Lexicographic comparison of tuples.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_09E_TUPLECMP_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_09E_TUPLECMP_H_
#include "09a_comparison.h"

namespace pyrt {

// Lexicographic comparison of tuples of different lengths (std::tuple only
// compares tuples of the same length). Returns -1, 0, or 1.
template <size_t I = 0, typename... A, typename... B>
int TupleCmp(const std::tuple<A...>& a, const std::tuple<B...>& b) {
  if constexpr (I == sizeof...(A) || I == sizeof...(B)) {
    if (I == sizeof...(A)) return I == sizeof...(B) ? 0 : -1;
    return 1;
  } else {
    if (std::get<I>(a) < std::get<I>(b)) return -1;
    if (std::get<I>(b) < std::get<I>(a)) return 1;
    return TupleCmp<I + 1>(a, b);
  }
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_09E_TUPLECMP_H_
