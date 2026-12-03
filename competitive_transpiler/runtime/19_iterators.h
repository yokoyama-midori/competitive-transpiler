// ---------------------------------------------------------------------------
// iter(x) / next(it): an iterator shares its position among all handles.
// An iterator is either a list of items (iter(list)) or a generator.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_19_ITERATORS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_19_ITERATORS_H_
#include "00_prelude.h"
#include "17_str_methods.h"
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

  // What a generator body calls for each `yield`.
  class Yielder {
   public:
    explicit Yielder(State* state) : state_(state) {}
    void operator()(const T& value) const {
      state_->pending = static_cast<Slot>(value);
      state_->co->Suspend();
    }

   private:
    State* state_;
  };

  template <typename F>
  static Iter Generate(F body) {
    Iter it;
    State* raw = it.state_.get();
    raw->co = std::make_unique<Coroutine>([raw, body]() mutable {
      Yielder yielder(raw);
      body(yielder);
    });
    return it;
  }

  bool HasNext() const {
    if (state_->co) {
      if (!state_->pending && !state_->co->finished()) state_->co->Resume();
      return state_->pending.has_value();
    }
    return state_->pos < state_->items.size();
  }
  Slot Next() const {
    if (!HasNext()) Fatal("StopIteration", "");
    if (state_->co) {
      Slot value = std::move(*state_->pending);
      state_->pending.reset();
      return value;
    }
    return state_->items[state_->pos++];
  }
  // The rest of the items; the iterator is exhausted afterwards.
  std::vector<Slot> TakeRest() const {
    if (state_->co) {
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

 private:
  struct State {
    std::vector<Slot> items;
    size_t pos = 0;
    std::unique_ptr<Coroutine> co;
    std::optional<Slot> pending;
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
  return Generate<std::tuple<Ts...>>([=](auto& yielder) mutable {
    while (true) {
      bool ok = true;
      auto take = [&ok](const auto& it) {
        using Item = decltype(it.Next());
        if (!ok || !it.HasNext()) {
          ok = false;
          return Item();
        }
        return it.Next();
      };
      std::tuple<Ts...> row{take(iters)...};
      if (!ok) return;
      yielder(row);
    }
  });
}

template <typename T>
Iter<std::tuple<Int, T>> EnumerateIter(const Iter<T>& it, Idx start) {
  return Generate<std::tuple<Int, T>>([=](auto& yielder) mutable {
    int64_t index = start;
    while (it.HasNext()) {
      yielder(std::tuple<Int, T>(Int(index), T(it.Next())));
      index++;
    }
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

// An iterator is always truthy, even when exhausted (as in CPython).
template <typename T>
bool Truth(const Iter<T>&) {
  return true;
}

// map(f, list) and filter(f, list): the mapped items are computed eagerly;
// the result is a one-shot iterator over them.
template <typename T, typename F>
auto MapIter(const List<T>& list, F f) {
  using R = std::decay_t<decltype(f(std::declval<T>()))>;
  std::vector<typename Iter<R>::Slot> items;
  items.reserve(list.vec().size());
  for (const auto& v : list.vec()) items.push_back(f(v));
  return Iter<R>(std::move(items));
}

// map(f, a, b, ...): stops at the shortest list.
template <typename F, typename T, typename... Ts>
auto MapIterN(F f, const List<T>& first, const List<Ts>&... rest) {
  const size_t n = std::min<size_t>({first.vec().size(), rest.vec().size()...});
  using R = std::decay_t<decltype(f(first.vec()[0], rest.vec()[0]...))>;
  std::vector<typename Iter<R>::Slot> items;
  items.reserve(n);
  for (size_t i = 0; i < n; ++i)
    items.push_back(f(first.vec()[i], rest.vec()[i]...));
  return Iter<R>(std::move(items));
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
