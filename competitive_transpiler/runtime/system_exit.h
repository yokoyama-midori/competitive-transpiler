// ---------------------------------------------------------------------------
// SystemExit: sys.exit, exit, quit, and the uncaught SystemExit status
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_SYSTEM_EXIT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_SYSTEM_EXIT_H_
#include <climits>
#include <variant>
#include "prelude.h"
#include "exception_detail.h"
#include "exceptions.h"

namespace rt {

// sys.exit must unwind through finally blocks and can be caught by user code.
[[noreturn]] inline void Exit() { throw PyException("SystemExit", {}); }

template <typename T>
[[noreturn]] void Exit(const T& code) {
  throw PyException("SystemExit", {ArgV(code)});
}

// Convert an integer SystemExit code like CPython: to C long, then to int.
// A value outside C long prints OverflowError and exits with status -1. The OS
// maps the int status to the process status (Windows keeps all 32 bits, POSIX
// keeps the low 8 bits).
[[noreturn]] inline void ExitWithInt(int64_t code) {
  if (code < static_cast<int64_t>(LONG_MIN) ||
      code > static_cast<int64_t>(LONG_MAX)) {
    std::fputs("OverflowError: Python int too large to convert to C long\n",
               stderr);
    ExitProcess(-1);
  }
  ExitProcess(static_cast<int>(code));
}

// Report an uncaught exception when SystemExit is possible. Only an uncaught
// SystemExit sets the process status; other exceptions use the regular report.
[[noreturn]] inline void ReportUncaughtWithSystemExit(const PyException& e) {
  if (e.type == "SystemExit") {
    std::fflush(stdout);
    if (e.args.empty()) ExitProcess(0);
    if (e.args.size() == 1) {
      const auto& code = e.args.front();
      if (std::holds_alternative<NoneType>(code)) ExitProcess(0);
      if (const auto* b = std::get_if<bool>(&code)) ExitProcess(*b);
      if (const auto* n = std::get_if<int64_t>(&code)) ExitWithInt(*n);
    }
    const auto text = e.Str();
    std::fwrite(text.data(), 1, text.size(), stderr);
    std::fputc('\n', stderr);
    ExitProcess(1);
  }
  ReportUncaught(e);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_SYSTEM_EXIT_H_
