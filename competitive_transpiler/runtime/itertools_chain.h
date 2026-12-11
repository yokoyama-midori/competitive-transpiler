// itertools.chain / zip_longest helpers / merge
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_CHAIN_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_CHAIN_H_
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
#include "itertools.h"

namespace pyrt {

template <typename T, typename... Us>
List<T> Chain(const List<Us>&... lists) {
  List<T> result;
  (result.vec().insert(result.vec().end(), lists.vec().begin(),
                       lists.vec().end()),
   ...);
  return result;
}

// zip(*rows): the columns, as tuples whose length is decided at run time (the
// shortest row decides the count).
template <typename T, typename Outer>
List<VTuple<T>> ZipStar(const Outer& outer) {
  const auto rows = AsList(outer);
  std::vector<std::vector<T>> cols;
  size_t n = std::numeric_limits<size_t>::max();
  for (const auto& r : rows.vec()) {
    const auto inner = AsList(r);
    cols.emplace_back(inner.vec().begin(), inner.vec().end());
    n = std::min(n, cols.back().size());
  }
  List<VTuple<T>> result;
  if (cols.empty()) return result;
  for (size_t j = 0; j < n; ++j) {
    std::vector<T> column;
    for (const auto& c : cols) column.push_back(c[j]);
    result.vec().push_back(VTuple<T>(std::move(column)));
  }
  return result;
}

template <typename T>
class Iter;

// zip(*[iter(x)] * k): the same iterator may appear several times.  Pull one
// item from each entry in turn; copies of an Iter share their position.
template <typename T>
List<VTuple<T>> ZipStar(const List<Iter<T>>& outer) {
  List<VTuple<T>> result;
  if (outer.vec().empty()) return result;
  while (true) {
    std::vector<T> column;
    for (const auto& it : outer.vec()) {
      if (!it.HasNext()) return result;
      column.push_back(static_cast<T>(it.Next()));
    }
    result.vec().push_back(VTuple<T>(std::move(column)));
  }
}

// heapq.merge(*iterables): repeatedly takes the smallest head (the earlier
// iterable wins a tie), as CPython does.
template <typename T, typename... Us>
List<T> Merge(const List<Us>&... lists) {
  std::vector<std::vector<T>> parts = {
      std::vector<T>(lists.vec().begin(), lists.vec().end())...};
  std::vector<size_t> pos(parts.size(), 0);
  List<T> result;
  while (true) {
    int best = -1;
    for (size_t i = 0; i < parts.size(); ++i) {
      if (pos[i] < parts[i].size() &&
          (best < 0 || parts[i][pos[i]] < parts[best][pos[best]]))
        best = static_cast<int>(i);
    }
    if (best < 0) break;
    result.vec().push_back(parts[best][pos[best]++]);
  }
  return result;
}

// chain.from_iterable(outer): T is the element type of the result.
template <typename T, typename Outer>
List<T> ChainFrom(const Outer& outer) {
  List<T> result;
  const auto lists = IterList(outer);
  for (const auto& inner : lists.vec()) {
    const auto items = IterList(inner);
    result.vec().insert(result.vec().end(), items.vec().begin(),
                        items.vec().end());
  }
  return result;
}

template <typename T>
List<T> ChainFrom(const List<Range>& outer) {
  List<T> result;
  for (const auto& r : outer.vec()) {
    List<Int> values = RangeToList(r);
    for (const auto& value : values.vec()) result.vec().push_back(value);
  }
  return result;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_CHAIN_H_
