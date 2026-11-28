// ---------------------------------------------------------------------------
// Input and output
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_07_IO_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_07_IO_H_
#include "00_prelude.h"
#include "06_to_str.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

inline void Out(const std::string& s, bool to_stderr = false) {
  if (to_stderr) {
    std::fflush(stdout);
    std::fwrite(s.data(), 1, s.size(), stderr);
    return;
  }
  std::fwrite(s.data(), 1, s.size(), stdout);
}

// print(*args, sep=sep, end=end)
template <typename... Args>
void Print(bool to_stderr, const Str& sep, const Str& end,
           const Args&... args) {
  std::string out;
  bool first = true;
  (
      (void)[&] {
        if (!first) out += sep;
        first = false;
        out += ToStr(args);
      }(),
      ...);
  out += end;
  Out(out, to_stderr);
}

// print(*list): each starred argument is wrapped in Spread().
template <typename T>
struct SpreadArg {
  const List<T>& list;
};

template <typename T>
SpreadArg<T> Spread(const List<T>& list) {
  return SpreadArg<T>{list};
}

template <typename T>
void AppendPart(std::vector<Str>& parts, const T& value) {
  parts.push_back(ToStr(value));
}

template <typename T>
void AppendPart(std::vector<Str>& parts, const SpreadArg<T>& spread) {
  for (const auto& item : spread.list.vec()) parts.push_back(ToStr(item));
}

template <typename... Args>
void PrintSpread(bool to_stderr, const Str& sep, const Str& end,
                 const Args&... args) {
  std::vector<Str> parts;
  (AppendPart(parts, args), ...);
  std::string out;
  for (size_t i = 0; i < parts.size(); ++i) {
    if (i > 0) out += sep;
    out += parts[i];
  }
  out += end;
  Out(out, to_stderr);
}

inline Str Input() {
  std::string line;
  if (!std::getline(std::cin, line)) {
    Fatal("EOFError", "EOF when reading a line");
  }
  return line;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_07_IO_H_
