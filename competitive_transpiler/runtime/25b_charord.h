// ---------------------------------------------------------------------------
// ord() and chr()
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_25B_CHARORD_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_25B_CHARORD_H_
#include "00_prelude.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

// ord(c): the code point of a one-character string (UTF-8 decoded).
inline int64_t Ord(const Str& s) {
  const auto* p = reinterpret_cast<const unsigned char*>(s.data());
  const size_t n = s.size();
  if (n == 1) return p[0];
  if (n == 2 && (p[0] & 0xE0) == 0xC0)
    return ((p[0] & 0x1F) << 6) | (p[1] & 0x3F);
  if (n == 3 && (p[0] & 0xF0) == 0xE0) {
    return ((p[0] & 0x0F) << 12) | ((p[1] & 0x3F) << 6) | (p[2] & 0x3F);
  }
  if (n == 4 && (p[0] & 0xF8) == 0xF0) {
    return ((p[0] & 0x07) << 18) | ((p[1] & 0x3F) << 12) |
           ((p[2] & 0x3F) << 6) | (p[3] & 0x3F);
  }
  Fatal("TypeError", "ord() expected a character, but string of length " +
                         std::to_string(n) + " found");
}

// chr(i): the one-character string (UTF-8 encoded).
inline Str Chr(Idx i) {
  if (i < 0 || i > 0x10FFFF)
    Fatal("ValueError", "chr() arg not in range(0x110000)");
  Str s;
  if (i < 0x80) {
    s += static_cast<char>(i);
  } else if (i < 0x800) {
    s += static_cast<char>(0xC0 | (i >> 6));
    s += static_cast<char>(0x80 | (i & 0x3F));
  } else if (i < 0x10000) {
    s += static_cast<char>(0xE0 | (i >> 12));
    s += static_cast<char>(0x80 | ((i >> 6) & 0x3F));
    s += static_cast<char>(0x80 | (i & 0x3F));
  } else {
    s += static_cast<char>(0xF0 | (i >> 18));
    s += static_cast<char>(0x80 | ((i >> 12) & 0x3F));
    s += static_cast<char>(0x80 | ((i >> 6) & 0x3F));
    s += static_cast<char>(0x80 | (i & 0x3F));
  }
  return s;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_25B_CHARORD_H_
