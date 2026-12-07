// ---------------------------------------------------------------------------
// print(*args) spread arguments
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_07C_SPREAD_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_07C_SPREAD_H_
#include "00_prelude.h"
#include "07_io.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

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
struct ValueSpreadArg {
  const ValueList<T>& list;
};

template <typename T>
ValueSpreadArg<T> Spread(const ValueList<T>& list) {
  return ValueSpreadArg<T>{list};
}

template <typename T>
void AppendPart(std::vector<Str>& parts, const T& value) {
  parts.push_back(ToStr(value));
}

template <typename T>
void AppendPart(std::vector<Str>& parts, const SpreadArg<T>& spread) {
  for (const auto& item : spread.list.vec()) parts.push_back(ToStr(item));
}

template <typename T>
void AppendPart(std::vector<Str>& parts, const ValueSpreadArg<T>& spread) {
  for (const auto& item : spread.list.vec()) parts.push_back(ToStr(item));
}

template <typename... Args>
void PrintSpread(const TextStream& stream, const Str& sep, const Str& end,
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

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_07C_SPREAD_H_
