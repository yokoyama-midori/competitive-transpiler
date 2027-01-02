// ---------------------------------------------------------------------------
// print(*args) spread arguments
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_SPREAD_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_SPREAD_H_
#include "prelude.h"
#include "io.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

// print(*list): each starred argument is wrapped in Spread().
template <typename T>
struct SpreadArg {
  List<T> list;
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
void PrintSpreadTo(const TextStream& stream, const Str& sep, const Str& end,
                   const Args&... args) {
  std::vector<Str> parts;
  (AppendPart(parts, args), ...);
  std::string out;
  for (size_t i = 0; i < parts.size(); ++i) {
    if (i > 0) out += sep;
    out += parts[i];
  }
  out += end;
  if (stream) StreamWrite(stream, out);
}

template <typename... Args>
void PrintSpread(const Args&... args) {
  std::vector<Str> parts;
  (AppendPart(parts, args), ...);
  Str out;
  std::string_view sep;
  for (const auto& part : parts) {
    out += sep;
    out += part;
    sep = " ";
  }
  out += '\n';
  if (const auto& stream = Stdout()) StreamWrite(stream, out);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_SPREAD_H_
