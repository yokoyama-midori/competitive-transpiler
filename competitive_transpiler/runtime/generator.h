// ---------------------------------------------------------------------------
// Generators: a generator function runs as a coroutine on its own stack
// so it is resumed lazily, one yield at a time, like in CPython.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_GENERATOR_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_GENERATOR_H_
#include <exception>
#include <functional>
#include "prelude.h"
#include "win_fiber.h"
#include "iterators.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

#ifdef _WIN32
class Coroutine : public WinFiber, public GeneratorRunner {
 public:
  explicit Coroutine(std::function<void()> body)
      : WinFiber(std::move(body), 1 << 20) {}
  bool finished() const override { return WinFiber::finished(); }
  void Resume() override { WinFiber::Resume(); }
  void Suspend() override { WinFiber::Suspend(); }
};
#else
class Coroutine : public GeneratorRunner {
 public:
  explicit Coroutine(std::function<void()> body) : body_(std::move(body)) {}
  Coroutine(const Coroutine&) = delete;
  Coroutine& operator=(const Coroutine&) = delete;
  ~Coroutine() { ReleaseStack(); }

  bool finished() const override { return finished_; }

  // Runs the body until its next Suspend() or its end.
  void Resume() override {
    if (finished_) return;
    if (stack_ == nullptr) {
      stack_ = AcquireStack();
      getcontext(&context_);
      context_.uc_stack.ss_sp = stack_;
      context_.uc_stack.ss_size = kStackBytes;
      context_.uc_link = &caller_;
      uintptr_t p = reinterpret_cast<uintptr_t>(this);
      makecontext(&context_, reinterpret_cast<void (*)()>(&Coroutine::Entry), 2,
                  static_cast<unsigned>(p >> 32),
                  static_cast<unsigned>(p & 0xffffffffU));
    }
    swapcontext(&caller_, &context_);
    if (finished_) ReleaseStack();
    if (raised_) {  // the body raised: the generator is finished, and the
                    // exception goes to whoever resumed it
      std::exception_ptr e = raised_;
      raised_ = nullptr;
      std::rethrow_exception(e);
    }
  }

  void Suspend() override { swapcontext(&context_, &caller_); }

 private:
  static constexpr size_t kStackBytes = 1 << 20;

  static std::vector<void*>& Pool() {
    static std::vector<void*> pool;
    return pool;
  }

  static void* AcquireStack() {
    auto& pool = Pool();
    if (!pool.empty()) {
      void* stack = pool.back();
      pool.pop_back();
      return stack;
    }
    void* stack = mmap(nullptr, kStackBytes, PROT_READ | PROT_WRITE,
                       MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    if (stack == MAP_FAILED)
      Fatal("MemoryError", "cannot allocate a generator stack");
    return stack;
  }

  void ReleaseStack() {
    if (stack_ == nullptr) return;
    if (Pool().size() < 64) {
      Pool().push_back(stack_);
    } else {
      munmap(stack_, kStackBytes);
    }
    stack_ = nullptr;
  }

  static void Entry(unsigned high, unsigned low) {
    Coroutine* self = reinterpret_cast<Coroutine*>(
        (static_cast<uintptr_t>(high) << 32) | static_cast<uintptr_t>(low));
    try {
      self->body_();
    } catch (...) {
      self->raised_ = std::current_exception();
    }
    self->finished_ = true;
  }

  std::function<void()> body_;
  ucontext_t context_;
  ucontext_t caller_;
  void* stack_ = nullptr;
  bool finished_ = false;
  std::exception_ptr raised_;
};
#endif

template <typename T, typename F>
Iter<T> Generate(F body) {
  return Iter<T>::template FromCoroutine<Coroutine>(std::move(body));
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_GENERATOR_H_
