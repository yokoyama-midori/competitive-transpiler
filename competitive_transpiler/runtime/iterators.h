// ---------------------------------------------------------------------------
// iter(x) / next(it): an iterator shares its position among all handles.
// An iterator may hold materialized items, a pull cursor, or a coroutine.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ITERATORS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ITERATORS_H_
#include <functional>
#include "prelude.h"
#include "io.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

// A generator runs as a coroutine on its own stack. An iterator only needs
// these operations; generator.h provides the concrete implementation.
class GeneratorRunner {
 public:
  virtual ~GeneratorRunner() = default;
  virtual bool finished() const = 0;
  virtual void Resume() = 0;
  virtual void Suspend() = 0;
};

template <typename T>
class Iter {
  struct State;

 public:
  using Elem = T;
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

  // Attaches a coroutine implementation to a new iterator; see Generate() in
  // generator.h.
  template <typename Co, typename F>
  static Iter FromCoroutine(F body) {
    Iter it;
    State* raw = it.state_.get();
    raw->gen_backed = true;
    raw->co = std::make_unique<Co>([raw, body = std::move(body)]() mutable {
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

  // A generator whose body returns a concrete cursor: `body` is called at the
  // first next() and returns the cursor whose items the generator yields. An
  // exception from the body or the cursor closes the generator.
  template <typename F>
  static Iter FromCursor(F body) {
    using Inner = std::decay_t<decltype(std::declval<F&>()())>;
    Iter it;
    State* raw = it.state_.get();
    raw->gen_backed = true;
    raw->pull = [raw, body = std::move(body),
                 inner =
                     std::optional<Inner>()]() mutable -> std::optional<Slot> {
      try {
        if (!inner) inner.emplace(body());
        auto value = (*inner)();
        if (!value) return std::nullopt;
        return static_cast<Slot>(std::move(*value));
      } catch (...) {
        raw->finished = true;
        throw;
      }
    };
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
    std::unique_ptr<GeneratorRunner> co;
    std::function<std::optional<Slot>()> pull;
    std::optional<Slot> pending;
    Slot sent;
    bool has_sent = false;
    bool gen_backed = false;
    bool finished = false;
  };
  std::shared_ptr<State> state_;
};

// A concrete cursor over a list: its position lives in the cursor, and the
// handle and index observe mutations of that list.
template <typename T>
class ListCursor {
 public:
  using Elem = T;
  using Slot = typename List<T>::Slot;

  explicit ListCursor(const List<T>& list) : list_(list) {}

  std::optional<Slot> operator()() {
    if (index_ >= list_.vec().size()) return std::nullopt;
    return list_.vec()[index_++];
  }

 private:
  List<T> list_;
  size_t index_ = 0;
};

// A concrete cursor over an existing iterator: it shares the iterator's
// position and takes the already-produced item.
template <typename T>
class IterCursor {
 public:
  using Elem = T;
  using Slot = typename Iter<T>::Slot;

  explicit IterCursor(const Iter<T>& it) : it_(it) {}

  std::optional<Slot> operator()() {
    if (!it_.HasNext()) return std::nullopt;
    return it_.TakePending();
  }

 private:
  Iter<T> it_;
};

template <typename T>
ListCursor<T> Cursor(const List<T>& list) {
  return ListCursor<T>(list);
}

template <typename T>
IterCursor<T> Cursor(const Iter<T>& it) {
  return IterCursor<T>(it);
}

// Boxes a concrete cursor into the lazy iterator type.
template <typename C>
Iter<typename C::Elem> BoxCursor(C cursor) {
  return Iter<typename C::Elem>::FromPull(std::move(cursor));
}

// A pull-based generator. `body` is stored in the iterator and runs at the
// first next(), not when the generator is created. It returns a concrete
// cursor whose items are yielded. send() is not available on a pull-based
// generator.
template <typename T, typename F>
Iter<T> CursorGenerator(F body) {
  return Iter<T>::FromCursor(std::move(body));
}

template <typename T>
Iter<T> IterOf(const List<T>& list) {
  return BoxCursor(Cursor(list));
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

// Text and binary views share a stream and differ only in the output type.
template <typename Text>
class StreamLineCursor {
 public:
  using Elem = Text;
  explicit StreamLineCursor(const TextStream& stream) : stream_(stream) {}

  std::optional<Text> operator()() {
    Str line =
        RequireOpenTextStream(stream_, "readline").readline(std::nullopt);
    if (line.empty()) return std::nullopt;
    return Text(std::move(line));
  }

 private:
  TextStream stream_;
};

inline Iter<Str> StreamLineIter(const TextStream& stream) {
  return BoxCursor(StreamLineCursor<Str>(stream));
}

// A cursor over the lines of a stream, yielding views that keep the shared
// input storage alive. An empty view marks the end of the stream.
class StreamLineViewCursor {
 public:
  using Elem = LineView;

  explicit StreamLineViewCursor(const TextStream& stream) : stream_(stream) {}

  std::optional<LineView> operator()() {
    LineView line = ReadLineView(stream_);
    if (line.view().empty()) return std::nullopt;
    return line;
  }

 private:
  TextStream stream_;
};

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

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ITERATORS_H_
