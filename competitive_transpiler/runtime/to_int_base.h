// ---------------------------------------------------------------------------
// String to integer conversion with an explicit base
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_TO_INT_BASE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_TO_INT_BASE_H_
#include "prelude.h"
#include "conversion.h"
#include "to_str.h"
#include "int_arith.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

// int(s, base): digits in the given base (2..36, or 0 to follow the prefix), an
// optional sign, and the prefix that matches the base (0x, 0o, 0b). A single
// underscore is allowed between digits and right after the prefix.
inline Int ToIntBase(const Str& original, Idx base) {
  if (base != 0 && (base < 2 || base > 36))
    Fatal("ValueError", "int() base must be >= 2 and <= 36, or 0");
  const Str s = Strip(original);
  size_t i = 0;
  bool negative = false;
  if (i < s.size() && (s[i] == '+' || s[i] == '-')) {
    negative = s[i] == '-';
    ++i;
  }
  int64_t b = base;
  bool prefixed = false;
  if (i + 1 < s.size() && s[i] == '0') {
    const char p =
        static_cast<char>(std::tolower(static_cast<unsigned char>(s[i + 1])));
    const int64_t pb = p == 'x' ? 16 : (p == 'o' ? 8 : (p == 'b' ? 2 : 0));
    if (pb != 0 && (b == 0 || b == pb)) {
      b = pb;
      i += 2;
      prefixed = true;
    }
  }
  if (b == 0) b = 10;
  const size_t digit_start = i;
  uint64_t value = 0;
  bool overflow = false;
  bool ok = true;
  bool seen_digit = false;
  bool underscore_ok =
      prefixed;  // an underscore may follow a prefix, or a digit
  bool last_underscore = false;
  for (; i < s.size() && ok; ++i) {
    const unsigned char c = static_cast<unsigned char>(s[i]);
    if (c == '_') {
      if (!underscore_ok) {
        ok = false;
        break;
      }
      underscore_ok = false;
      last_underscore = true;
      continue;
    }
    int64_t d;
    if (c >= '0' && c <= '9') {
      d = c - '0';
    } else if (std::isalpha(c)) {
      d = std::tolower(c) - 'a' + 10;
    } else {
      ok = false;
      break;
    }
    if (d >= b) {
      ok = false;
      break;
    }
    seen_digit = true;
    underscore_ok = true;
    last_underscore = false;
    const uint64_t ud = static_cast<uint64_t>(d);
    if (value > (UINT64_MAX - ud) / static_cast<uint64_t>(b)) overflow = true;
    value = value * static_cast<uint64_t>(b) + ud;
  }
  if (!seen_digit || last_underscore) ok = false;
  if (!ok) {
    Fatal("ValueError", "invalid literal for int() with base " +
                            std::to_string(base) + ": " + Repr(original));
  }
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
  {
    Str ds;  // digits (excluding underscores)
    for (size_t k = digit_start; k < s.size(); ++k) {
      if (s[k] != '_') ds += s[k];
    }
    return Int::FromString(negative ? "-" + ds : ds, static_cast<int>(b));
  }
#endif
  if (value > (negative ? 9223372036854775808ULL : 9223372036854775807ULL))
    overflow = true;
#ifndef COMPETITIVE_TRANSPILER_INT_WRAP
  if (overflow) IntOverflow();
#endif
  (void)overflow;
  return static_cast<int64_t>(negative ? 0 - value : value);
}

// int(x, base) on a union: strings and bytes parse with the base, and other
// arms raise TypeError. VisitValue is found through ADL from union.h.
template <typename T>
Int UnionToIntBase(const T& u, Idx base) {
  return VisitValue(u, [&](const auto& x) -> Int {
    using U = std::decay_t<decltype(x)>;
    if constexpr (std::is_base_of_v<std::string, U>) {
      return ToIntBase(static_cast<const std::string&>(x), base);
    } else {
      Fatal("TypeError", "int() can't convert non-string with explicit base");
    }
  });
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_TO_INT_BASE_H_
