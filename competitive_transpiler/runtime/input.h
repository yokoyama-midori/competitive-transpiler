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

namespace rt {

inline LineView InputLineView(const Str& prompt = "") {
  if (!Stdin()) Fatal("RuntimeError", "input(): lost sys.stdin");
  if (!Stdout()) Fatal("RuntimeError", "input(): lost sys.stdout");
  if (!prompt.empty()) StreamWrite(Stdout(), prompt);
  StreamFlush(Stdout());
  LineView line = ReadLineView(Stdin());
  if (line.view().empty()) Fatal("EOFError", "EOF when reading a line");
  if (line.view().back() == '\n') return line.Prefix(line.view().size() - 1);
  return line;
}

inline Str Input(const Str& prompt = "") {
  const auto line = InputLineView(prompt);
  return Str(line.view());
}
}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_INPUT_H_
