// ---------------------------------------------------------------------------
// iter(x) / next(it): an iterator shares its position among all handles.
// An iterator is either a list of items (iter(list)) or a generator.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_19_ITERATORS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_19_ITERATORS_H_
#include "00_prelude.h"
#include "07_io.h"
#include "18_generator.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

template <typename T>
class Iter {
  struct State;

 public:
  using Slot = typename Storage<T>::Type;

  Iter() : state_(std::make_shared<State>()) {}
  explicit Iter(std::vector<Slot> items) : state_(std::make_shared<State>()) {
    state_->items = std::move(items);
  }

  // Conversion between differently-typed iterators (recursive generator types
  // are truncated by the transpiler, so a generator may be stored in a slot of
  // a shallower iterator type).
  template <typename U>
  Iter(const Iter<U>& other) : state_(std::make_shared<State>()) {
    state_->gen_backed = other.IsGenerator();
    state_->pull = [other]() -> std::optional<Slot> {
      if (!other.HasNext()) return std::nullopt;
      return static_cast<Slot>(other.Next());
    };
  }

  // What a generator body calls for each `yield`.
  class Yielder {
   public:
    explicit Yielder(State* state) : state_(state) {}
    // Yields value and returns what was sent in (by send(), or Slot() for
    // next()).
    Slot operator()(const T& value) const {
      state_->pending = static_cast<Slot>(value);
      state_->co->Suspend();
      Slot sent = state_->has_sent ? state_->sent : Slot();
      state_->sent = Slot();
      state_->has_sent = false;
      return sent;
    }

   private:
    State* state_;
  };

  template <typename F>
  static Iter Generate(F body) {
    Iter it;
    State* raw = it.state_.get();
    raw->gen_backed = true;
    raw->co = std::make_unique<Coroutine>([raw, body]() mutable {
      Yielder yielder(raw);
      body(yielder);
    });
    return it;
  }

  template <typename F>
  static Iter FromPull(F pull) {
    Iter it;
    it.state_->pull = std::move(pull);
    return it;
  }

  bool HasNext() const {
    if (state_->pull) {
      if (!state_->pending && !state_->finished) {
        state_->pending = state_->pull();
        if (!state_->pending) state_->finished = true;
      }
      return state_->pending.has_value();
    }
    if (state_->co) {
      if (!state_->pending && !state_->co->finished()) state_->co->Resume();
      return state_->pending.has_value();
    }
    return state_->pos < state_->items.size();
  }
  Slot Next() const {
    if (!HasNext()) Fatal("StopIteration", "");
    return TakePending();
  }
  // Generator.send(value): resume the coroutine, delivering value as the result
  // of the current yield.
  Slot Send(const Slot& value) const {
    if (state_->co == nullptr)
      Fatal("AttributeError", "'iterator' object has no attribute 'send'");
    if (state_->finished || state_->co->finished()) Fatal("StopIteration", "");
    state_->sent = value;
    state_->has_sent = true;
    if (!HasNext()) Fatal("StopIteration", "");
    return TakePending();
  }
  bool IsGenerator() const {
    return state_->co != nullptr || state_->gen_backed;
  }

  // The rest of the items; the iterator is exhausted afterwards.
  std::vector<Slot> TakeRest() const {
    if (state_->co || state_->pull) {
      std::vector<Slot> rest;
      while (HasNext()) rest.push_back(Next());
      return rest;
    }
    std::vector<Slot> rest(
        state_->items.begin() + static_cast<std::ptrdiff_t>(state_->pos),
        state_->items.end());
    state_->pos = state_->items.size();
    return rest;
  }
  const void* Id() const { return state_.get(); }

  Slot TakePending() const {
    if (state_->co || state_->pull) {
      Slot value = std::move(*state_->pending);
      state_->pending.reset();
      return value;
    }
    return state_->items[state_->pos++];
  }

 private:
  struct State {
    std::vector<Slot> items;
    size_t pos = 0;
    std::unique_ptr<Coroutine> co;
    std::function<std::optional<Slot>()> pull;
    std::optional<Slot> pending;
    Slot sent;
    bool has_sent = false;
    bool gen_backed = false;
    bool finished = false;
  };
  std::shared_ptr<State> state_;
};

template <typename T, typename F>
Iter<T> Generate(F body) {
  return Iter<T>::Generate(std::move(body));
}

// zip(...) / enumerate(...) over iterators: items are taken one at a time, in
// argument order.
template <typename... Ts>
Iter<std::tuple<Ts...>> ZipIter(const Iter<Ts>&... iters) {
  using Result = std::tuple<Ts...>;
  return Iter<Result>::FromPull([=]() mutable -> std::optional<Result> {
    bool ok = true;
    auto take = [&ok](const auto& it) {
      using Item = decltype(it.Next());
      if (!ok || !it.HasNext()) {
        ok = false;
        return Item();
      }
      return it.Next();
    };
    Result row{take(iters)...};
    if (!ok) return std::nullopt;
    return row;
  });
}

template <typename T>
Iter<std::tuple<Int, T>> EnumerateIter(const Iter<T>& it, Idx start) {
  using Result = std::tuple<Int, T>;
  return Iter<Result>::FromPull(
      [it,
       index = static_cast<int64_t>(start)]() mutable -> std::optional<Result> {
        if (!it.HasNext()) return std::nullopt;
        Result row(Int(index), T(it.Next()));
        index++;
        return row;
      });
}

// yield from <generator> / yield from <list>
template <typename Y, typename T>
void YieldFromIter(const Y& yielder, const Iter<T>& it) {
  while (it.HasNext()) yielder(it.Next());
}

template <typename Y, typename T>
void YieldFromList(const Y& yielder, const List<T>& list) {
  for (size_t i = 0; i < list.vec().size(); i++) yielder(list.vec()[i]);
}

template <typename T>
Iter<T> IterOf(const List<T>& list) {
  return Iter<T>(std::vector<typename List<T>::Slot>(list.vec().begin(),
                                                     list.vec().end()));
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

// An iterator is always truthy, even when exhausted (as in CPython).
template <typename T>
bool Truth(const Iter<T>&) {
  return true;
}

template <typename T, typename F>
auto MapIter(const List<T>& list, F f) {
  using R = std::decay_t<decltype(f(std::declval<T>()))>;
  using Slot = typename Iter<R>::Slot;
  return Iter<R>::FromPull(
      [list, f, index = size_t{0}]() mutable -> std::optional<Slot> {
        if (index >= list.vec().size()) return std::nullopt;
        auto value = list.vec()[index++];
        return static_cast<Slot>(f(value));
      });
}

template <typename T>
Iter<T> MapInput(const Iter<T>& it) {
  return it;
}

template <typename T>
Iter<T> MapInput(const List<T>& list) {
  using Slot = typename Iter<T>::Slot;
  return Iter<T>::FromPull(
      [list, index = size_t{0}]() mutable -> std::optional<Slot> {
        if (index >= list.vec().size()) return std::nullopt;
        return list.vec()[index++];
      });
}

template <typename T, typename F>
auto MapIter(const Iter<T>& it, F f) {
  using R = std::decay_t<decltype(f(std::declval<T>()))>;
  using Slot = typename Iter<R>::Slot;
  return Iter<R>::FromPull([it, f]() mutable -> std::optional<Slot> {
    if (!it.HasNext()) return std::nullopt;
    return static_cast<Slot>(f(it.Next()));
  });
}

template <typename F, typename... Ts>
auto MapIterN(F f, const Iter<Ts>&... iters) {
  return MapIter(ZipIter(iters...), [f](const std::tuple<Ts...>& values) {
    return std::apply(f, values);
  });
}

// map(f, a, b, ...): stops at the shortest list.
template <typename F, typename T, typename... Ts>
auto MapIterN(F f, const List<T>& first, const List<Ts>&... rest) {
  using R = std::decay_t<decltype(f(first.vec()[0], rest.vec()[0]...))>;
  using Slot = typename Iter<R>::Slot;
  return Iter<R>::FromPull(
      [f, first, rest..., index = size_t{0}]() mutable -> std::optional<Slot> {
        if (index >=
            std::min<size_t>({first.vec().size(), rest.vec().size()...}))
          return std::nullopt;
        size_t i = index++;
        return static_cast<Slot>(f(first.vec()[i], rest.vec()[i]...));
      });
}

template <size_t N, typename T>
std::array<typename Iter<T>::Slot, N> UnpackIter(const Iter<T>& it) {
  std::array<typename Iter<T>::Slot, N> result{};
  for (size_t i = 0; i < N; ++i) {
    if (!it.HasNext()) {
      Fatal("ValueError", "not enough values to unpack (expected " +
                              std::to_string(N) + ", got " + std::to_string(i) +
                              ")");
    }
    result[i] = it.Next();
  }
  if (it.HasNext()) {
    it.Next();
    Fatal("ValueError",
          "too many values to unpack (expected " + std::to_string(N) + ")");
  }
  return result;
}

template <size_t N, typename T, typename F>
auto UnpackMap(const List<T>& list, F f) {
  using R = std::decay_t<decltype(f(std::declval<T>()))>;
  using Slot = typename Storage<R>::Type;
  std::array<Slot, N> result{};
  size_t index = 0;
  for (; index < N; ++index) {
    if (index >= list.vec().size()) {
      Fatal("ValueError", "not enough values to unpack (expected " +
                              std::to_string(N) + ", got " +
                              std::to_string(index) + ")");
    }
    auto value = list.vec()[index];
    result[index] = static_cast<Slot>(f(value));
  }
  if (index < list.vec().size()) {
    auto value = list.vec()[index];
    (void)f(value);
    Fatal("ValueError",
          "too many values to unpack (expected " + std::to_string(N) + ")");
  }
  return result;
}

template <typename T, typename F>
Iter<T> FilterIter(const List<T>& list, F pred) {
  std::vector<typename Iter<T>::Slot> items;
  for (const auto& x : list.vec()) {
    if (Truth(pred(x))) items.push_back(x);
  }
  return Iter<T>(std::move(items));
}

template <typename T>
Iter<T> FilterTruthyIter(const List<T>& list) {
  std::vector<typename Iter<T>::Slot> items;
  for (const auto& x : list.vec()) {
    if (Truth(x)) items.push_back(x);
  }
  return Iter<T>(std::move(items));
}

template <typename T>
bool HasNext(const Iter<T>& it) {
  return it.HasNext();
}

// `x in it`: consumes the iterator up to the first match (as in CPython).
template <typename T, typename U>
bool In(const U& x, const Iter<T>& it) {
  while (it.HasNext()) {
    if (it.Next() == x) return true;
  }
  return false;
}

template <typename T>
typename Iter<T>::Slot Next(const Iter<T>& it) {
  return it.Next();
}

// Iterating a text stream yields its lines, each ending in "\n" except possibly
// the last.
inline Iter<Str> StreamLineIter(const TextStream& stream) {
  return Iter<Str>::FromPull([stream]() -> std::optional<Str> {
    Str line = RequireOpenTextStream(stream, "readline").readline(std::nullopt);
    if (line.empty()) return std::nullopt;
    return line;
  });
}

template <typename T>
typename Iter<T>::Slot Send(const Iter<T>& it,
                            const typename Iter<T>::Slot& value) {
  return it.Send(value);
}

template <typename T>
bool IsGenerator(const Iter<T>& it) {
  return it.IsGenerator();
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

template <typename T, typename U>
T NextOr(const Iter<T>& it, const U& fallback) {
  return it.HasNext() ? static_cast<T>(it.Next()) : static_cast<T>(fallback);
}

template <typename T>
List<T> AsList(const Iter<T>& it) {
  List<T> result;
  result.vec() = it.TakeRest();
  return result;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_19_ITERATORS_H_
