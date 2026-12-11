// math.prod
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_MATH_PROD_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_MATH_PROD_H_
#include <array>
#include <cstring>
#include "prelude.h"
#include "exceptions.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

// math.prod(iterable, *, start=1): int
// products check overflow (IMul). Products mixing float
// are multiplied left to right.
template <typename T, typename S>
auto MathProd(const List<T>& items, S start) {
  if constexpr (std::is_floating_point_v<T> || std::is_floating_point_v<S>) {
    if (items.vec().empty() && !std::is_floating_point_v<S>) {
      Fatal("NotImplementedError",
            "math.prod of an empty float list: the result would be an int in "
            "Python");
    }
    double acc = static_cast<double>(start);
    for (const auto& x : items.vec()) acc *= static_cast<double>(x);
    return acc;
  } else {
    Int acc = static_cast<Int>(start);
    for (const auto& x : items.vec()) acc = IMul(acc, static_cast<Int>(x));
    return acc;
  }
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_MATH_PROD_H_
