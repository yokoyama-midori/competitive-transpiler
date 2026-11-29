// ---------------------------------------------------------------------------
// Built-in functions

// range のループの次の値。i + step
// がオーバーフローするときは、ループを終える値（stop）にする
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_15_BUILTINS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_15_BUILTINS_H_
#include "00_prelude.h"
#include "14_set_methods.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

inline int64_t RangeNext(int64_t i, int64_t stop, int64_t step) {
  int64_t next;
  return __builtin_add_overflow(i, step, &next) ? stop : next;
}

inline List<Int> RangeList(int64_t start, int64_t stop, int64_t step) {
  if (step == 0) Fatal("ValueError", "range() arg 3 must not be zero");
  List<Int> result;
  if (step > 0) {
    for (int64_t i = start; i < stop; i = RangeNext(i, stop, step))
      result.vec().push_back(i);
  } else {
    for (int64_t i = start; i > stop; i = RangeNext(i, stop, step))
      result.vec().push_back(i);
  }
  return result;
}

// len(range(start, stop, step)):
// 要素を並べずに、個数を計算する（オーバーフローしないように 128 ビットで）
inline int64_t RangeLen(int64_t start, int64_t stop, int64_t step) {
  if (step == 0) Fatal("ValueError", "range() arg 3 must not be zero");
  const __int128 s = start, e = stop, d = step;
  if (d > 0) return e > s ? static_cast<int64_t>((e - s + d - 1) / d) : 0;
  return s > e ? static_cast<int64_t>((s - e + (-d) - 1) / (-d)) : 0;
}

inline bool RangeContinues(int64_t i, int64_t stop, int64_t step) {
  return step > 0 ? i < stop : i > stop;
}

inline void CheckRangeStep(int64_t step) {
  if (step == 0) Fatal("ValueError", "range() arg 3 must not be zero");
}

template <typename R, typename T>
R Sum(const List<T>& list) {
  if constexpr (std::is_floating_point_v<R>) {
    // CPython 3.12 以降と同じ、補償付き（Neumaier）加算。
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

// 2 つの数の型の共通の型（Int と double
// は、double。それ以外は、std::common_type）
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

template <typename T, typename F>
auto Map(const List<T>& list, F f) {
  using R = std::decay_t<decltype(f(std::declval<T>()))>;
  List<R> result;
  result.vec().reserve(list.vec().size());
  for (const auto& v : list.vec()) result.vec().push_back(f(v));
  return result;
}

template <typename T>
List<T> ListOf(const List<T>& list) {
  return Copy(list);
}

// list(x) when the type of x is not known where the call is written (list
// passed as a function to map, ...).
template <typename T>
List<T> ListCall(const List<T>& list) {
  return Copy(list);
}
template <typename X>
auto ListCall(const X& x) {
  return AsList(x);
}

// zip(a, b, ...) as a list of tuples (used outside the head of a for loop).
template <typename... Ts>
List<std::tuple<Ts...>> ZipList(const List<Ts>&... lists) {
  const int64_t n = std::min({lists.size()...});
  List<std::tuple<Ts...>> result;
  result.vec().reserve(static_cast<size_t>(n));
  for (size_t i = 0; i < static_cast<size_t>(n); ++i) {
    result.vec().push_back(std::tuple<Ts...>(lists.vec()[i]...));
  }
  return result;
}

// enumerate(list, start) as a list of (index, element) tuples.
template <typename T>
List<std::tuple<Int, T>> EnumerateList(const List<T>& list, Idx start) {
  List<std::tuple<Int, T>> result;
  result.vec().reserve(list.vec().size());
  int64_t i = start;
  for (const auto& v : list.vec()) {
    result.vec().push_back(std::tuple<Int, T>(Int(i++), v));
  }
  return result;
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline Int RangeLen(const Int& start, const Int& stop, const Int& step) {
  if (step.is_zero()) Fatal("ValueError", "range() arg 3 must not be zero");
  if (step.sign() > 0)
    return stop > start ? (stop - start + step - Int(1)) / step : Int();
  return start > stop ? (start - stop + (-step) - Int(1)) / (-step) : Int();
}
inline List<Int> RangeList(const Int& start, const Int& stop, const Int& step) {
  if (step.is_zero()) Fatal("ValueError", "range() arg 3 must not be zero");
  List<Int> result;
  Int i = start;
  if (step.sign() > 0) {
    for (; i < stop; i = i + step) result.vec().push_back(i);
  } else {
    for (; i > stop; i = i + step) result.vec().push_back(i);
  }
  return result;
}
#endif

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_15_BUILTINS_H_
