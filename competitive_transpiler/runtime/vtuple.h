// ---------------------------------------------------------------------------
// tuple[T, ...]: a tuple whose length is decided at run time (the result of
// itertools.permutations, tuple(list), ...). Immutable and hashable.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_VTUPLE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_VTUPLE_H_
#include "prelude.h"
#include "list.h"
#include "index_slice.h"
#include "tuplecmp.h"
#include "dict.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

template <typename T>
class VTuple {
 public:
  using Slot = typename Storage<T>::Type;

  VTuple() : items_(std::make_shared<std::vector<Slot>>()) {}
  explicit VTuple(std::vector<Slot> items)
      : items_(std::make_shared<std::vector<Slot>>(std::move(items))) {}

  int64_t size() const { return static_cast<int64_t>(items_->size()); }
  const std::vector<Slot>& vec() const { return *items_; }
  const void* Id() const { return items_.get(); }

 private:
  std::shared_ptr<std::vector<Slot>> items_;
};

template <typename T, typename U>
int64_t TupleCount(const VTuple<T>& tuple, const U& x) {
  int64_t count = 0;
  for (const auto& v : tuple.vec()) count += TupleElemEq(v, x) ? 1 : 0;
  return count;
}

template <typename T, typename U>
int64_t TupleIndex(const VTuple<T>& tuple, const U& x) {
  for (int64_t i = 0; i < tuple.size(); ++i) {
    if (TupleElemEq(tuple.vec()[static_cast<size_t>(i)], x)) return i;
  }
  Fatal("ValueError", "tuple.index(x): x not in tuple");
}

template <typename T>
struct Hasher<VTuple<T>> {
  size_t operator()(const VTuple<T>& value) const {
    size_t seed = value.vec().size();
    for (const auto& x : value.vec()) {
      seed ^=
          Hasher<T>()(x) + 0x9e3779b97f4a7c15ULL + (seed << 6) + (seed >> 2);
    }
    return seed;
  }
};

template <typename T>
int64_t VTupleLen(const VTuple<T>& t) {
  return t.size();
}

template <typename T>
bool Truth(const VTuple<T>& t) {
  return t.size() != 0;
}

template <typename T>
typename VTuple<T>::Slot VTupleAt(const VTuple<T>& t, Idx i) {
  return t.vec()[static_cast<size_t>(
      NormalizeIndex(i, t.size(), "tuple index out of range"))];
}

template <typename T>
void CheckUnpack(const VTuple<T>& t, Idx expected) {
  if (t.size() == expected) return;
  if (t.size() > expected) {
    Fatal("ValueError", "too many values to unpack (expected " +
                            std::to_string(expected) + ")");
  }
  Fatal("ValueError", "not enough values to unpack (expected " +
                          std::to_string(expected) + ", got " +
                          std::to_string(t.size()) + ")");
}

template <typename T>
List<T> AsList(const VTuple<T>& t) {
  List<T> result;
  result.vec().assign(t.vec().begin(), t.vec().end());
  return result;
}

template <typename T, typename U>
VTuple<T> VTupleOf(const List<U>& list) {
  std::vector<typename VTuple<T>::Slot> items(list.vec().begin(),
                                              list.vec().end());
  return VTuple<T>(std::move(items));
}

template <typename T, typename U>
bool VTupleIn(const U& x, const VTuple<T>& t) {
  for (const auto& item : t.vec()) {
    if (item == x) return true;
  }
  return false;
}

template <typename T>
bool operator==(const VTuple<T>& a, const VTuple<T>& b) {
  return a.vec() == b.vec();
}
template <typename T>
bool operator!=(const VTuple<T>& a, const VTuple<T>& b) {
  return !(a.vec() == b.vec());
}
template <typename T>
bool operator<(const VTuple<T>& a, const VTuple<T>& b) {
  return a.vec() < b.vec();
}
template <typename T>
bool operator<=(const VTuple<T>& a, const VTuple<T>& b) {
  return !(b.vec() < a.vec());
}
template <typename T>
bool operator>(const VTuple<T>& a, const VTuple<T>& b) {
  return b.vec() < a.vec();
}
template <typename T>
bool operator>=(const VTuple<T>& a, const VTuple<T>& b) {
  return !(a.vec() < b.vec());
}

template <typename T>
VTuple<T> VTupleSlice(const VTuple<T>& t, std::optional<int64_t> lo,
                      std::optional<int64_t> hi, std::optional<int64_t> step) {
  const SliceBounds b = SliceIndices(t.size(), lo, hi, step);
  std::vector<typename VTuple<T>::Slot> items;
  items.reserve(static_cast<size_t>(b.length));
  int64_t i = b.start;
  for (int64_t k = 0; k < b.length; ++k, i += b.step) {
    items.push_back(t.vec()[static_cast<size_t>(i)]);
  }
  return VTuple<T>(std::move(items));
}

template <typename T>
VTuple<T> VTupleAdd(const VTuple<T>& a, const VTuple<T>& b) {
  std::vector<typename VTuple<T>::Slot> items = a.vec();
  items.insert(items.end(), b.vec().begin(), b.vec().end());
  return VTuple<T>(std::move(items));
}

// tuple[T, ...] and a fixed-length tuple: == / != compare the length and the
// elements.
template <typename T, typename... Ts>
bool operator==(const VTuple<T>& a, const std::tuple<Ts...>& b) {
  if (a.size() != static_cast<int64_t>(sizeof...(Ts))) return false;
  size_t i = 0;
  bool equal = true;
  std::apply(
      [&](const auto&... xs) {
        ((equal = equal && (a.vec()[i++] == xs)), ...);
      },
      b);
  return equal;
}
template <typename T, typename... Ts>
bool operator==(const std::tuple<Ts...>& b, const VTuple<T>& a) {
  return a == b;
}
template <typename T, typename... Ts>
bool operator!=(const VTuple<T>& a, const std::tuple<Ts...>& b) {
  return !(a == b);
}
template <typename T, typename... Ts>
bool operator!=(const std::tuple<Ts...>& b, const VTuple<T>& a) {
  return !(a == b);
}

// tuple[T, ...] + a fixed-length tuple (either order)
template <typename T, typename... Ts>
VTuple<T> VTupleAdd(const VTuple<T>& a, const std::tuple<Ts...>& b) {
  std::vector<typename VTuple<T>::Slot> items = a.vec();
  std::apply(
      [&](const auto&... xs) { (items.push_back(static_cast<T>(xs)), ...); },
      b);
  return VTuple<T>(std::move(items));
}
template <typename T, typename... Ts>
VTuple<T> VTupleAdd(const std::tuple<Ts...>& a, const VTuple<T>& b) {
  std::vector<typename VTuple<T>::Slot> items;
  std::apply(
      [&](const auto&... xs) { (items.push_back(static_cast<T>(xs)), ...); },
      a);
  items.insert(items.end(), b.vec().begin(), b.vec().end());
  return VTuple<T>(std::move(items));
}

template <typename T>
VTuple<T> VTupleMul(const VTuple<T>& t, Idx n) {
  std::vector<typename VTuple<T>::Slot> items;
  for (int64_t i = 0; i < n; ++i)
    items.insert(items.end(), t.vec().begin(), t.vec().end());
  return VTuple<T>(std::move(items));
}

template <typename T>
VTuple<T> VTupleMul(Idx n, const VTuple<T>& t) {
  return VTupleMul(t, n);
}

// Element-wise conversions between tuples with different element types.
template <typename T>
struct IsTupleTarget<VTuple<T>> : std::true_type {};

template <typename T, typename U>
struct TupleConvertTraits<VTuple<T>, VTuple<U>> : std::true_type {
  static VTuple<T> Convert(const VTuple<U>& x) {
    std::vector<typename VTuple<T>::Slot> items;
    items.reserve(x.vec().size());
    for (const auto& e : x.vec())
      items.push_back(
          static_cast<typename VTuple<T>::Slot>(ConvertValue<T>(e)));
    return VTuple<T>(std::move(items));
  }
};

template <typename T, typename... Ts>
struct TupleConvertTraits<VTuple<T>, std::tuple<Ts...>> : std::true_type {
  static VTuple<T> Convert(const std::tuple<Ts...>& t) {
    std::vector<typename VTuple<T>::Slot> items;
    items.reserve(sizeof...(Ts));
    std::apply(
        [&](const auto&... xs) {
          (items.push_back(
               static_cast<typename VTuple<T>::Slot>(ConvertValue<T>(xs))),
           ...);
        },
        t);
    return VTuple<T>(std::move(items));
  }
};

// A tuple as a tuple[T, ...]: the same elements (a tuple is immutable, so this
// is a copy of values).
template <typename T, typename... Ts>
VTuple<T> ToVTuple(const std::tuple<Ts...>& t) {
  std::vector<typename VTuple<T>::Slot> items;
  items.reserve(sizeof...(Ts));
  std::apply(
      [&](const auto&... xs) {
        (items.push_back(static_cast<typename VTuple<T>::Slot>(T(xs))), ...);
      },
      t);
  return VTuple<T>(std::move(items));
}

template <typename T, typename... Ts>
std::optional<VTuple<T>> ToOptVTuple(
    const std::optional<std::tuple<Ts...>>& o) {
  if (!o.has_value()) return std::nullopt;
  return ToVTuple<T>(*o);
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
template <typename T>
VTuple<T> VTupleSlice(const VTuple<T>& t, const std::optional<Int>& lo,
                      const std::optional<Int>& hi,
                      const std::optional<Int>& step) {
  return VTupleSlice(t, BoundOf(lo), BoundOf(hi), BoundOf(step));
}
#endif

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_VTUPLE_H_
