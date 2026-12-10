// ---------------------------------------------------------------------------
// input()
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_INPUT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_INPUT_H_
#include "prelude.h"
#include "io.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

inline Str Input(const Str& prompt = "") {
  if (!Stdin()) Fatal("RuntimeError", "input(): lost sys.stdin");
  if (!Stdout()) Fatal("RuntimeError", "input(): lost sys.stdout");
  if (!prompt.empty()) StreamWrite(Stdout(), prompt);
  StreamFlush(Stdout());
  Str line = StreamReadline(Stdin());
  if (line.empty()) Fatal("EOFError", "EOF when reading a line");
  if (line.back() == '\n') line.pop_back();
  return line;
}
}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_INPUT_H_
