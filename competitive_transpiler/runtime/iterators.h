// ---------------------------------------------------------------------------
// iter(x) / next(it): an iterator shares its position among all handles.
// An iterator is either a list of items (iter(list)) or a generator.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ITERATORS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ITERATORS_H_
#include "prelude.h"
#include "io.h"
#include "generator.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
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

template <typename T>
bool HasNext(const Iter<T>& it) {
  return it.HasNext();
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

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ITERATORS_H_
