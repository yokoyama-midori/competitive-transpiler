// ---------------------------------------------------------------------------
// input()
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_07B_INPUT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_07B_INPUT_H_
#include "00_prelude.h"
#include "07_io.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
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

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_07B_INPUT_H_
