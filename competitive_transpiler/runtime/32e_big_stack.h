// ---------------------------------------------------------------------------
// large stack for deep recursion (sys.setrecursionlimit)
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_32E_BIG_STACK_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_32E_BIG_STACK_H_
#include "00_prelude.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

// Runs fn on a large stack, so that deep recursion works after
// sys.setrecursionlimit().
inline void RunWithLargeStack(void (*fn)()) {
  static ucontext_t main_context;
  static ucontext_t run_context;
  static void (*target)();
  static std::exception_ptr
      raised;  // an exception cannot leave the entry function of the context
  constexpr size_t kStackBytes = size_t{1} << 30;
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
}
}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_32E_BIG_STACK_H_
