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

  explicit List(std::shared_ptr<std::vector<Slot>> items)
      : items_(std::move(items)) {}

  int64_t size() const { return static_cast<int64_t>(items_->size()); }
  std::vector<Slot>& vec() const { return *items_; }
  const void* Id() const { return items_.get(); }

 private:
  std::shared_ptr<std::vector<Slot>> items_;
};

// Numeric rows have distinct, stable vector addresses but can share a control
// block. Keep blocks small: a surviving row retains its neighbors' storage.
template <typename T>
List<List<T>> EmptyRows(int64_t count) {
  using Row = std::vector<typename List<T>::Slot>;
  List<List<T>> result;
  auto& rows = result.vec();
  rows.reserve(static_cast<size_t>(count));
  while (count > 0) {
    const auto n = static_cast<size_t>(std::min<int64_t>(count, 32));
    auto block = std::make_shared<std::vector<Row>>(n);
    for (Row& row : *block)
      rows.emplace_back(std::shared_ptr<Row>(block, &row));
    count -= static_cast<int64_t>(n);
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
