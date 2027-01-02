// ---------------------------------------------------------------------------
// large stack for deep recursion (sys.setrecursionlimit)
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_BIG_STACK_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_BIG_STACK_H_
#include <exception>
#include "prelude.h"
#include "win_fiber.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

// Runs fn on a large stack, so that deep recursion works after
// sys.setrecursionlimit().
inline void RunWithLargeStack(void (*fn)()) {
  constexpr size_t kStackBytes = size_t{1} << 30;
#ifdef _WIN32
  WinFiber(fn, kStackBytes).Resume();
#else
  static ucontext_t main_context;
  static ucontext_t run_context;
  static void (*target)();
  static std::exception_ptr
      raised;  // an exception cannot leave the entry function of the context
  void* stack =
      mmap(nullptr, kStackBytes, PROT_READ | PROT_WRITE,
           MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_STACK, -1, 0);
  if (stack == MAP_FAILED) {
    fn();
    return;
  }
  target = fn;
  getcontext(&run_context);
  run_context.uc_stack.ss_sp = stack;
  run_context.uc_stack.ss_size = kStackBytes;
  run_context.uc_link = &main_context;
  makecontext(
      &run_context,
      [] {
        try {
          target();
        } catch (...) {
          raised = std::current_exception();
        }
      },
      0);
  swapcontext(&main_context, &run_context);
  if (raised) std::rethrow_exception(raised);
#endif
}
}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_BIG_STACK_H_
