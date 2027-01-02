#ifndef COMPETITIVE_TRANSPILER_RUNTIME_WIN_FIBER_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_WIN_FIBER_H_
#include <exception>
#include <functional>
#include "prelude.h"

#ifdef _WIN32

namespace rt {

// Reserve the requested stack but let Windows commit pages on demand.
class WinFiber {
 public:
  WinFiber(std::function<void()> body, size_t reserve)
      : body_(std::move(body)), reserve_(reserve) {}
  WinFiber(const WinFiber&) = delete;
  WinFiber& operator=(const WinFiber&) = delete;
  ~WinFiber() {
    if (fiber_) DeleteFiber(fiber_);
  }

  bool finished() const { return finished_; }
  void Suspend() { SwitchToFiber(caller_); }

  void Resume() {
    if (finished_) return;
    // A generator can be resumed by a different caller after each yield.
    caller_ =
        IsThreadAFiber() ? GetCurrentFiber() : ConvertThreadToFiber(nullptr);
    if (!caller_) Fatal("MemoryError", "cannot convert thread to fiber");
    if (!fiber_) {
      fiber_ = CreateFiberEx(0, reserve_, 0, Entry, this);
      if (!fiber_) Fatal("MemoryError", "cannot allocate fiber stack");
    }
    SwitchToFiber(fiber_);
    if (!finished_) return;
    DeleteFiber(fiber_);
    fiber_ = nullptr;
    if (raised_) std::rethrow_exception(raised_);
  }

 private:
  static void WINAPI Entry(void* data) {
    auto* self = static_cast<WinFiber*>(data);
    try {
      self->body_();
    } catch (...) {
      self->raised_ = std::current_exception();
    }
    self->finished_ = true;
    // Returning from a Windows fiber entry point would terminate the thread.
    self->Suspend();
  }

  std::function<void()> body_;
  size_t reserve_;
  void* caller_ = nullptr;
  void* fiber_ = nullptr;
  bool finished_ = false;
  std::exception_ptr raised_;
};

}  // namespace rt
#endif
#endif  // COMPETITIVE_TRANSPILER_RUNTIME_WIN_FIBER_H_
