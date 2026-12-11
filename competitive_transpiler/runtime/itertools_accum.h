// itertools.accumulate
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_ACCUM_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_ACCUM_H_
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

// accumulate(list[, func][, initial=...])
template <typename Acc, typename T, typename F>
List<Acc> Accumulate(const List<T>& list, F f) {
  List<Acc> result;
  bool first = true;
  Acc acc{};
  for (const auto& x : list.vec()) {
    acc = first ? static_cast<Acc>(x) : static_cast<Acc>(f(acc, x));
    first = false;
    result.vec().push_back(acc);
  }
  return result;
}

template <typename Acc, typename T, typename F, typename I>
List<Acc> Accumulate(const List<T>& list, F f, const I& init) {
  List<Acc> result;
  Acc acc = static_cast<Acc>(init);
  result.vec().push_back(acc);
  for (const auto& x : list.vec()) {
    acc = static_cast<Acc>(f(acc, x));
    result.vec().push_back(acc);
  }
  return result;
}

template <typename A, typename B>
auto OpAdd(const A& a, const B& b) -> decltype(a + b);

template <typename Acc, typename T>
List<Acc> AccumulateAdd(const List<T>& list) {
  return Accumulate<Acc>(
      list, [](const auto& a, const auto& b) { return OpAdd(a, b); });
}

template <typename Acc, typename T, typename I>
List<Acc> AccumulateAdd(const List<T>& list, const I& init) {
  return Accumulate<Acc>(
      list, [](const auto& a, const auto& b) { return OpAdd(a, b); }, init);
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_ACCUM_H_
