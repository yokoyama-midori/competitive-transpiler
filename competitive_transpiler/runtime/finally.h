// ---------------------------------------------------------------------------
// the finally clause of a try statement
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_FINALLY_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_FINALLY_H_
#include "prelude.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

// The `finally` clause of a try statement: its body runs when the enclosing
// block is left, however that happens (falling off the end, return, break,
// continue, or an exception).
class Finally {
 public:
  explicit Finally(std::function<void()> body) : body_(std::move(body)) {}
  Finally(const Finally&) = delete;
  Finally& operator=(const Finally&) = delete;
  ~Finally() noexcept(false) { body_(); }

 private:
  std::function<void()> body_;
};

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_FINALLY_H_
