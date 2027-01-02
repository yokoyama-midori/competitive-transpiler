// ---------------------------------------------------------------------------
// Cursor adapters for zip/enumerate/map/filter/flat-map, yield from, `in`, join
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ITER_OPS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ITER_OPS_H_
#include <array>
#include "iterators.h"
#include "truth.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

template <typename C>
using CursorSlot = typename Storage<typename C::Elem>::Type;

// Views a cursor slot as its element type without copying when they differ
// only in storage (bool items are held as Bool8 in slots).
template <typename T>
decltype(auto) CursorElem(const typename Storage<T>::Type& slot) {
  if constexpr (std::is_same_v<T, typename Storage<T>::Type>) {
    return (slot);
  } else {
    return static_cast<T>(slot);
  }
}

template <typename C, typename F>
class MapCursor {
 public:
  using Elem = std::decay_t<decltype(std::declval<F&>()(
      std::declval<typename C::Elem>()))>;
  using Slot = typename Storage<Elem>::Type;

  MapCursor(C cursor, F mapper)
      : cursor_(std::move(cursor)), mapper_(std::move(mapper)) {}

  std::optional<Slot> operator()() {
    auto value = cursor_();
    if (!value) return std::nullopt;
    return static_cast<Slot>(mapper_(CursorElem<typename C::Elem>(*value)));
  }

 private:
  C cursor_;
  F mapper_;
};

template <typename C, typename P>
class FilterCursor {
 public:
  using Elem = typename C::Elem;
  using Slot = typename Storage<Elem>::Type;

  FilterCursor(C cursor, P pred)
      : cursor_(std::move(cursor)), pred_(std::move(pred)) {}

  std::optional<Slot> operator()() {
    for (;;) {
      auto value = cursor_();
      if (!value) return std::nullopt;
      if (Truth(pred_(CursorElem<Elem>(*value)))) return value;
    }
  }

 private:
  C cursor_;
  P pred_;
};

template <typename C, typename P>
class TakeWhileCursor {
 public:
  using Elem = typename C::Elem;
  using Slot = typename Storage<Elem>::Type;

  TakeWhileCursor(C cursor, P pred)
      : cursor_(std::move(cursor)), pred_(std::move(pred)) {}

  std::optional<Slot> operator()() {
    if (done_) return std::nullopt;
    auto value = cursor_();
    if (value && Truth(pred_(CursorElem<Elem>(*value)))) return value;
    done_ = true;
    return std::nullopt;
  }

 private:
  C cursor_;
  P pred_;
  bool done_ = false;
};

template <typename C, typename F>
class FlatMapCursor {
 public:
  using Inner = std::decay_t<decltype(std::declval<F&>()(
      std::declval<typename C::Elem>()))>;
  using Elem = typename Inner::Elem;
  using Slot = typename Storage<Elem>::Type;

  FlatMapCursor(C outer, F mapper)
      : outer_(std::move(outer)), mapper_(std::move(mapper)) {}

  std::optional<Slot> operator()() {
    for (;;) {
      if (inner_) {
        auto value = (*inner_)();
        if (value) return value;
        inner_.reset();
      }
      auto value = outer_();
      if (!value) return std::nullopt;
      inner_.emplace(mapper_(CursorElem<typename C::Elem>(*value)));
    }
  }

 private:
  C outer_;
  F mapper_;
  std::optional<Inner> inner_;
};

template <typename... Cs>
class ZipCursor {
 public:
  using Elem = std::tuple<typename Cs::Elem...>;
  using Slot = typename Storage<Elem>::Type;

  explicit ZipCursor(Cs... cursors) : cursors_(std::move(cursors)...) {}

  std::optional<Slot> operator()() {
    if constexpr (sizeof...(Cs) == 0) {
      return std::nullopt;
    } else {
      return Pull(std::index_sequence_for<Cs...>{});
    }
  }

 private:
  template <size_t... Is>
  std::optional<Slot> Pull(std::index_sequence<Is...>) {
    using Row = std::tuple<std::optional<CursorSlot<Cs>>...>;
    Row row;
    if (!((std::get<Is>(row) = std::get<Is>(cursors_)()) && ...))
      return std::nullopt;
    return Slot{
        static_cast<typename Cs::Elem>(std::move(*std::get<Is>(row)))...};
  }

  std::tuple<Cs...> cursors_;
};

template <typename C>
class EnumerateCursor {
 public:
  using Elem = std::tuple<Int, typename C::Elem>;
  using Slot = typename Storage<Elem>::Type;

  EnumerateCursor(C cursor, Idx start)
      : cursor_(std::move(cursor)), index_(static_cast<int64_t>(start)) {}

  std::optional<Slot> operator()() {
    auto value = cursor_();
    if (!value) return std::nullopt;
    Slot row{Int(index_), static_cast<typename C::Elem>(std::move(*value))};
    ++index_;
    return row;
  }

 private:
  C cursor_;
  int64_t index_;
};

// map(f, a, b, ...): stops at the shortest cursor.
template <typename F, typename... Cs>
class MapCursorN {
 public:
  using Elem = std::decay_t<decltype(std::apply(
      std::declval<F&>(),
      std::declval<const std::tuple<typename Cs::Elem...>&>()))>;
  using Slot = typename Storage<Elem>::Type;

  MapCursorN(F mapper, Cs... cursors)
      : cursor_(std::move(cursors)...), mapper_(std::move(mapper)) {}

  std::optional<Slot> operator()() {
    auto values = cursor_();
    if (!values) return std::nullopt;
    return static_cast<Slot>(std::apply(mapper_, *values));
  }

 private:
  ZipCursor<Cs...> cursor_;
  F mapper_;
};

// yield from <generator> / yield from <list>
template <typename Y, typename T>
void YieldFromIter(const Y& yielder, const Iter<T>& it) {
  while (it.HasNext()) yielder(it.Next());
}

template <typename Y, typename T>
void YieldFromList(const Y& yielder, const List<T>& list) {
  for (size_t i = 0; i < list.vec().size(); i++) yielder(list.vec()[i]);
}

// iter(callable, sentinel): call the function until it returns the sentinel.
template <typename T, typename F>
Iter<T> IterUntil(F f, const T& sentinel) {
  return Iter<T>::FromPull(
      [f = std::move(f), sentinel]() -> std::optional<typename Iter<T>::Slot> {
        T value = f();
        if (value == sentinel) return std::nullopt;
        return static_cast<typename Iter<T>::Slot>(value);
      });
}

template <size_t N, typename C>
auto UnpackCursor(C cursor) {
  std::array<typename Storage<typename C::Elem>::Type, N> result{};
  for (size_t i = 0; i < N; ++i) {
    auto value = cursor();
    if (!value) {
      Fatal("ValueError", "not enough values to unpack (expected " +
                              std::to_string(N) + ", got " + std::to_string(i) +
                              ")");
    }
    result[i] = std::move(*value);
  }
  // Conversion of the first excess item may itself raise.
  if (cursor()) {
    Fatal("ValueError",
          "too many values to unpack (expected " + std::to_string(N) + ")");
  }
  return result;
}

// `x in it`: consumes the iterator up to the first match (as in CPython).
template <typename T, typename U>
bool IterIn(const U& x, const Iter<T>& it) {
  while (it.HasNext()) {
    if (it.Next() == x) return true;
  }
  return false;
}

inline Str JoinIter(const Str& sep, const Iter<Str>& it) {
  Str result;
  bool first = true;
  while (it.HasNext()) {
    Str part = it.Next();
    if (!first) result += sep;
    first = false;
    result += part;
  }
  return result;
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ITER_OPS_H_
