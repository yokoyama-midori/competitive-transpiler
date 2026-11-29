#ifndef COMPETITIVE_TRANSPILER_RUNTIME_48_ATEXIT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_48_ATEXIT_H_

#include "00_prelude.h"
#include "32_exceptions.h"

namespace pyrt {

inline std::vector<std::function<void()>>& ExitHandlers() {
  static auto* handlers = new std::vector<std::function<void()>>;
  return *handlers;
}

inline void RunRegisteredExitHandlers() {
  auto& handlers = ExitHandlers();
  for (size_t i = handlers.size(); i > 0; --i) {
    auto handler = handlers[i - 1];
    try {
      handler();
    } catch (const PyException& e) {
      std::fprintf(stderr, "Exception ignored in atexit callback: %s: %s\n",
                   e.type.c_str(), e.Str().c_str());
    }
  }
}

template <typename R>
std::function<R()> RegisterExitHandler(std::function<R()> handler) {
  ExitHandlers().emplace_back(handler);
  run_exit_handlers = RunRegisteredExitHandlers;
  return handler;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_48_ATEXIT_H_
