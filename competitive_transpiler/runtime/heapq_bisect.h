// ---------------------------------------------------------------------------
// Binary min-heaps and partition searches for sorted lists.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_HEAPQ_BISECT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_HEAPQ_BISECT_H_
#include <array>
#include "prelude.h"
#include "list.h"
#include "int_arith.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

template <typename V>
void HeapRepairRoot(V& heap, size_t root) {
  // Find the insertion point on the minimum-child path before writing to it.
  // Choosing the right branch on ties keeps the observable list layout stable.
  std::array<size_t, std::numeric_limits<size_t>::digits> path;
  path[0] = root;
  size_t depth = 0;
  while (path[depth] < heap.size() / 2) {
    const size_t left = path[depth] * 2 + 1;
    const size_t right = left + 1;
    path[++depth] =
        right == heap.size() || heap[left] < heap[right] ? left : right;
  }
  const typename V::value_type value = heap[root];
  while (depth != 0 && value < heap[path[depth]]) --depth;
  for (size_t level = 0; level < depth; ++level)
    heap[path[level]] = heap[path[level + 1]];
  heap[path[depth]] = value;
}

template <typename T, typename U>
void HeapPush(const List<T>& heap, const U& x) {
  heap.vec().push_back(x);
  auto& values = heap.vec();
  std::push_heap(values.begin(), values.end(),
                 [](const auto& a, const auto& b) { return b < a; });
}

template <typename T>
typename List<T>::Slot HeapPop(const List<T>& heap) {
  auto& v = heap.vec();
  if (v.empty()) Fatal("IndexError", "index out of range");
  auto last = v.back();
  v.pop_back();
  if (v.empty()) return last;
  auto result = v[0];
  v[0] = last;
  HeapRepairRoot(v, 0);
  return result;
}

template <typename T>
void Heapify(const List<T>& heap) {
  const size_t n = heap.vec().size();
  for (size_t i = n / 2; i-- > 0;) HeapRepairRoot(heap.vec(), i);
}

template <typename T, typename U>
typename List<T>::Slot HeapReplace(const List<T>& heap, const U& x) {
  auto& v = heap.vec();
  if (v.empty()) Fatal("IndexError", "index out of range");
  auto result = v[0];
  v[0] = x;
  HeapRepairRoot(v, 0);
  return result;
}

template <typename T, typename U>
typename List<T>::Slot HeapPushPop(const List<T>& heap, const U& x) {
  auto& v = heap.vec();
  if (!v.empty() && v[0] < x) {
    auto result = v[0];
    v[0] = x;
    HeapRepairRoot(v, 0);
    return result;
  }
  return x;
}

template <typename T>
class Deque;
template <typename T>
class VTuple;

template <typename V>
int64_t SeqSize(const V& values) {
  return static_cast<int64_t>(values.size());
}

template <typename... Ts>
int64_t SeqSize(const std::tuple<Ts...>&) {
  return static_cast<int64_t>(sizeof...(Ts));
}

template <typename V, typename Before>
bool SeqBefore(const V& values, int64_t index, Before&& before) {
  return before(values.vec()[static_cast<size_t>(index)]);
}

template <size_t I = 0, typename Tuple, typename Before>
bool TupleBefore(const Tuple& values, int64_t index, Before&& before) {
  if constexpr (I == std::tuple_size_v<Tuple>) {
    return false;
  } else {
    if (index == static_cast<int64_t>(I)) return before(std::get<I>(values));
    return TupleBefore<I + 1>(values, index, before);
  }
}

template <typename... Ts, typename Before>
bool SeqBefore(const std::tuple<Ts...>& values, int64_t index,
               Before&& before) {
  return TupleBefore(values, index, before);
}

template <typename T>
void SeqIndexError(const List<T>&) {
  Fatal("IndexError", "list index out of range");
}

template <typename T>
void SeqIndexError(const Deque<T>&) {
  Fatal("IndexError", "deque index out of range");
}

template <typename T>
void SeqIndexError(const VTuple<T>&) {
  Fatal("IndexError", "tuple index out of range");
}

template <typename... Ts>
void SeqIndexError(const std::tuple<Ts...>&) {
  Fatal("IndexError", "tuple index out of range");
}

template <typename V, typename Before>
int64_t BisectPartition(const V& values, int64_t first, int64_t last,
                        Before before) {
  if (first < 0) Fatal("ValueError", "lo must be non-negative");
  const auto size = SeqSize(values);
  if (last < 0) last = size;
  int64_t count = last > first ? last - first : 0;
  while (count != 0) {
    const int64_t half = count / 2;
    const int64_t probe = first + half;
    if (probe >= size) SeqIndexError(values);
    if (!SeqBefore(values, probe, before)) {
      count = half;
      continue;
    }
    first = probe + 1;
    count -= half + 1;
  }
  return first;
}

template <typename V, typename U>
int64_t BisectLeft(const V& values, const U& x, Idx lo = 0, Idx hi = -1) {
  return BisectPartition(values, lo, hi,
                         [&](const auto& value) { return value < x; });
}

template <typename V, typename U>
int64_t BisectRight(const V& values, const U& x, Idx lo = 0, Idx hi = -1) {
  return BisectPartition(values, lo, hi,
                         [&](const auto& value) { return !(x < value); });
}

template <typename T, typename U>
void InsortLeft(const List<T>& list, const U& x, Idx lo = 0, Idx hi = -1) {
  int64_t i = BisectLeft(list, x, lo, hi);
  auto& values = list.vec();
  values.insert(
      values.begin() + std::min(i, static_cast<int64_t>(values.size())), x);
}

template <typename T, typename U>
void InsortLeft(const Deque<T>& deque, const U& x, Idx lo = 0, Idx hi = -1) {
  DequeInsert(deque, BisectLeft(deque, x, lo, hi), x);
}

template <typename T, typename U>
void InsortRight(const List<T>& list, const U& x, Idx lo = 0, Idx hi = -1) {
  int64_t i = BisectRight(list, x, lo, hi);
  auto& values = list.vec();
  values.insert(
      values.begin() + std::min(i, static_cast<int64_t>(values.size())), x);
}

template <typename T, typename U>
void InsortRight(const Deque<T>& deque, const U& x, Idx lo = 0, Idx hi = -1) {
  DequeInsert(deque, BisectRight(deque, x, lo, hi), x);
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_HEAPQ_BISECT_H_
