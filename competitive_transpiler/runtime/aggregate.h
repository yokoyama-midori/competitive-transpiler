// ---------------------------------------------------------------------------
// Aggregates (sum/min/max/any/all)
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_AGGREGATE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_AGGREGATE_H_
#include "prelude.h"
#include "truth.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

template <typename R, typename T>
R Sum(const List<T>& list) {
  if constexpr (std::is_floating_point_v<R>) {
    // Compensated (Neumaier) addition, as in CPython 3.12+.
    R total = 0.0;
    R comp = 0.0;
    for (const auto& v : list.vec()) {
      const R x = static_cast<R>(v);
      const R t = total + x;
      if (std::isfinite(x)) {
        if (std::fabs(total) >= std::fabs(x)) {
          comp += (total - t) + x;
        } else {
          comp += (x - t) + total;
        }
      }
      total = t;
    }
    if (comp != 0.0 && std::isfinite(comp)) total += comp;
    return total;
  } else {
    R total = 0;
    for (const auto& v : list.vec()) {
      if constexpr (std::is_same_v<R, Int>) {
        total = IAdd(total, static_cast<Int>(v));
      } else {
        total += v;
      }
    }
    return total;
  }
}

// Common type of two number types (Int and double
// gives double; otherwise std::common_type).
template <typename A, typename B, typename = void>
struct CommonNumImpl {
  using type = std::common_type_t<A, B>;
};
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
template <typename A, typename B>
struct CommonNumImpl<
    A, B,
    std::enable_if_t<std::is_same_v<A, Int> && std::is_floating_point_v<B>>> {
  using type = B;
};
template <typename A, typename B>
struct CommonNumImpl<
    A, B,
    std::enable_if_t<std::is_floating_point_v<A> && std::is_same_v<B, Int>>> {
  using type = A;
};
template <typename A, typename B>
struct CommonNumImpl<
    A, B, std::enable_if_t<std::is_same_v<A, Int> && std::is_same_v<B, Int>>> {
  using type = Int;
};
template <typename A, typename B>
struct CommonNumImpl<
    A, B,
    std::enable_if_t<(std::is_same_v<A, Int> && std::is_integral_v<B>) ||
                     (std::is_integral_v<A> && std::is_same_v<B, Int>)>> {
  using type = Int;
};
#endif
template <typename A, typename B>
using CommonNum = typename CommonNumImpl<A, B>::type;

template <typename A, typename B>
CommonNum<A, B> Min(A a, B b) {
  return b < a ? static_cast<CommonNum<A, B>>(b)
               : static_cast<CommonNum<A, B>>(a);
}
template <typename A, typename B>
CommonNum<A, B> Max(A a, B b) {
  return b > a ? static_cast<CommonNum<A, B>>(b)
               : static_cast<CommonNum<A, B>>(a);
}
template <typename A, typename B, typename... Rest>
auto Min(A a, B b, Rest... rest) {
  return Min(Min(a, b), rest...);
}
template <typename A, typename B, typename... Rest>
auto Max(A a, B b, Rest... rest) {
  return Max(Max(a, b), rest...);
}

template <typename T>
T Min(const List<T>& list) {
  if (list.vec().empty()) {
    Fatal("ValueError", "min() iterable argument is empty");
  }
  T best = list.vec()[0];
  for (const auto& v : list.vec()) {
    if (v < best) best = v;
  }
  return best;
}

template <typename T>
T Max(const List<T>& list) {
  if (list.vec().empty()) {
    Fatal("ValueError", "max() iterable argument is empty");
  }
  T best = list.vec()[0];
  for (const auto& v : list.vec()) {
    if (v > best) best = v;
  }
  return best;
}

template <typename T>
bool Any(const List<T>& list) {
  for (const auto& v : list.vec()) {
    if (Truth(v)) return true;
  }
  return false;
}

template <typename T>
bool All(const List<T>& list) {
  for (const auto& v : list.vec()) {
    if (!Truth(v)) return false;
  }
  return true;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_AGGREGATE_H_
