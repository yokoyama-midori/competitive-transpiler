// ---------------------------------------------------------------------------
// List
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_LIST_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_LIST_H_
#include "containers.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {
template <typename T>
class List {
 public:
  using Slot = typename Storage<T>::Type;

  List() : items_(std::make_shared<std::vector<Slot>>()) {}

  template <typename A>
  List(std::allocator_arg_t, const A& alloc)
      : items_(std::allocate_shared<std::vector<Slot>>(alloc)) {}

  int64_t size() const { return static_cast<int64_t>(items_->size()); }
  std::vector<Slot>& vec() const { return *items_; }
  const void* Id() const { return items_.get(); }

 private:
  std::shared_ptr<std::vector<Slot>> items_;
};

// Group row handles into small arenas. Each control block keeps its arena
// alive, but each vector releases its own elements on the last row reference.
template <typename T>
struct RowAllocator {
  using value_type = T;
  std::shared_ptr<std::pmr::monotonic_buffer_resource> arena;

  explicit RowAllocator(size_t bytes)
      : arena(std::make_shared<std::pmr::monotonic_buffer_resource>(bytes)) {}
  template <typename U>
  RowAllocator(const RowAllocator<U>& other) noexcept : arena(other.arena) {}
  T* allocate(size_t n) {
    return std::pmr::polymorphic_allocator<T>(arena.get()).allocate(n);
  }
  void deallocate(T*, size_t) noexcept {}
  template <typename U>
  bool operator==(const RowAllocator<U>& other) const noexcept {
    return arena == other.arena;
  }
  template <typename U>
  bool operator!=(const RowAllocator<U>& other) const noexcept {
    return !(*this == other);
  }
};

template <typename T>
List<List<T>> EmptyRows(int64_t count) {
  List<List<T>> result;
  auto& rows = result.vec();
  rows.reserve(static_cast<size_t>(count));
  while (count > 0) {
    const int64_t batch = std::min<int64_t>(count, 128);
    RowAllocator<char> alloc(static_cast<size_t>(batch) * 64);
    for (int64_t i = 0; i < batch; ++i)
      rows.emplace_back(std::allocator_arg, alloc);
    count -= batch;
  }
  return result;
}

// list[int] -> list[float] and the like: a new list with converted elements.
template <typename T, typename U>
List<T> ConvertList(const List<U>& list) {
  List<T> result;
  result.vec().reserve(list.vec().size());
  for (const auto& x : list.vec())
    result.vec().push_back(static_cast<T>(
        x));  // Some types, such as Int to double, do not convert implicitly
  return result;
}

template <typename T>
struct ListElemTraits {
  static constexpr bool is_list = false;
};

template <typename T>
struct ListElemTraits<List<T>> {
  static constexpr bool is_list = true;
  using elem = T;
};

template <typename T, typename U>
List<T> ConvertListDeep(const List<U>& list);

// Element-wise conversion that also descends into nested lists (None -> empty
// optional, int -> float, ...).
template <typename T, typename U>
T ConvertValue(const U& x) {
  if constexpr (ListElemTraits<T>::is_list) {
    return ConvertListDeep<typename ListElemTraits<T>::elem>(x);
  } else {
    return static_cast<T>(x);
  }
}

template <typename T>
T ConvertValue(const NoneType&) {
  if constexpr (OptionalTraits<T>::is_optional) {
    return std::nullopt;
  } else {
    return T{};
  }
}

template <typename T, typename U>
List<T> ConvertListDeep(const List<U>& list) {
  List<T> result;
  result.vec().reserve(list.vec().size());
  for (const auto& x : list.vec()) result.vec().push_back(ConvertValue<T>(x));
  return result;
}

template <typename T>
List<T> MakeList(std::initializer_list<T> values) {
  List<T> result;
  result.vec().assign(values.begin(), values.end());
  return result;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_LIST_H_
