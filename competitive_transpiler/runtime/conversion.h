// ---------------------------------------------------------------------------
// Type conversion
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_CONVERSION_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_CONVERSION_H_
#include "prelude.h"
#include "to_str.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

inline bool IsSpace(char c) {
  return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\f' ||
         c == '\v';
}

inline Str Strip(const Str& s) {
  size_t begin = 0;
  size_t end = s.size();
  while (begin < end && IsSpace(s[begin])) ++begin;
  while (end > begin && IsSpace(s[end - 1])) --end;
  return s.substr(begin, end - begin);
}

inline Str LStrip(const Str& s) {
  size_t begin = 0;
  while (begin < s.size() && IsSpace(s[begin])) ++begin;
  return s.substr(begin);
}

inline Str RStrip(const Str& s) {
  size_t end = s.size();
  while (end > 0 && IsSpace(s[end - 1])) --end;
  return s.substr(0, end);
}

// Reads decimal digits from s at *pos, allowing single underscores between
// digits ("1_000"), like Python's numeric literals. Appends the digits (without
// underscores) to *out. Returns false if no digit was read.
inline bool ReadDigits(const Str& s, size_t* pos, Str* out) {
  const size_t begin = *pos;
  bool prev_is_digit = false;
  while (*pos < s.size()) {
    const char c = s[*pos];
    if (c >= '0' && c <= '9') {
      out->push_back(c);
      prev_is_digit = true;
      ++*pos;
    } else if (c == '_' && prev_is_digit && *pos + 1 < s.size() &&
               s[*pos + 1] >= '0' && s[*pos + 1] <= '9') {
      prev_is_digit = false;
      ++*pos;
    } else {
      break;
    }
  }
  return *pos > begin;
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_CONVERSION_H_
