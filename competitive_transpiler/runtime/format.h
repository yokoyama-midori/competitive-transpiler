// ---------------------------------------------------------------------------
// format(value, spec) and f-string format specifications
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_FORMAT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_FORMAT_H_
#include <cctype>
#include <cstring>
#include "prelude.h"
#include "repr_basic.h"
#include "float_str.h"
#include "int_arith.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

struct FormatSpec {
  char fill = ' ';
  char align = 0;  // '<' '>' '^' '=' or 0 (default)
  char sign = '-';
  bool fill_given = false;  // whether a fill character was specified
  bool alt = false;
  bool neg_zero = true;  // false: drop the sign of a rounded -0 (z flag)
  bool zero = false;
  char grouping = 0;  // ',' or '_' or 0
  int64_t width = 0;
  int64_t precision = -1;
  char type = 0;
};

[[noreturn]] inline void BadFormat(const char* what) {
  Fatal("ValueError", what);
}

inline FormatSpec ParseFormatSpec(const Str& spec) {
  FormatSpec f;
  size_t i = 0;
  const size_t n = spec.size();
  auto is_align = [](char c) {
    return c == '<' || c == '>' || c == '^' || c == '=';
  };
  if (n >= 2 && is_align(spec[1])) {
    f.fill = spec[0];
    f.fill_given = true;
    f.align = spec[1];
    i = 2;
  } else if (n >= 1 && is_align(spec[0])) {
    f.align = spec[0];
    i = 1;
  }
  if (i < n && (spec[i] == '+' || spec[i] == '-' || spec[i] == ' ')) {
    f.sign = spec[i++];
  }
  if (i < n && spec[i] == 'z') {
    f.neg_zero = false;
    ++i;
  }
  if (i < n && spec[i] == '#') {
    f.alt = true;
    ++i;
  }
  if (i < n && spec[i] == '0') {
    f.zero = true;
    ++i;
  }
  while (i < n && spec[i] >= '0' && spec[i] <= '9') {
    f.width = f.width * 10 + (spec[i++] - '0');
  }
  if (i < n && (spec[i] == ',' || spec[i] == '_')) f.grouping = spec[i++];
  if (i < n && spec[i] == '.') {
    ++i;
    if (i >= n || spec[i] < '0' || spec[i] > '9') {
      BadFormat("Format specifier missing precision");
    }
    f.precision = 0;
    while (i < n && spec[i] >= '0' && spec[i] <= '9') {
      f.precision = f.precision * 10 + (spec[i++] - '0');
    }
  }
  if (i < n) f.type = spec[i++];
  if (i < n) BadFormat("Invalid format specifier");
  return f;
}

// Inserts a thousands separator into the leading run of digits of `digits`.
inline Str GroupDigits(const Str& digits, char sep) {
  size_t end = 0;
  while (end < digits.size() && digits[end] >= '0' && digits[end] <= '9') ++end;
  Str out;
  for (size_t i = 0; i < end; ++i) {
    if (i > 0 && (end - i) % 3 == 0) out += sep;
    out += digits[i];
  }
  return out + digits.substr(end);
}

// Pads sign + prefix + body to the width of the spec.
inline Str PadFormatted(const FormatSpec& f, const Str& sign_prefix, Str body,
                        char default_align) {
  if (f.grouping != 0) body = GroupDigits(body, f.grouping);
  char align = f.align;
  char fill = f.fill;
  if (align == 0 && f.zero) {
    align = '=';
    fill = '0';
  } else if (f.zero && !f.fill_given) {
    fill = '0';  // 0 is a fill character even with a position such as '<08'
  }
  if (align == 0) align = default_align;
  const int64_t length = static_cast<int64_t>(sign_prefix.size() + body.size());
  const int64_t pad = f.width > length ? f.width - length : 0;
  switch (align) {
    case '<':
      return sign_prefix + body + Str(pad, fill);
    case '^':
      return Str(pad / 2, fill) + sign_prefix + body + Str(pad - pad / 2, fill);
    case '=':
      return sign_prefix + Str(pad, fill) + body;
    default:
      return Str(pad, fill) + sign_prefix + body;
  }
}

inline Str SignString(const FormatSpec& f, bool negative) {
  if (negative) return "-";
  if (f.sign == '+') return "+";
  if (f.sign == ' ') return " ";
  return "";
}

[[noreturn]] inline void UnknownFormatCode(char type, const char* object) {
  Fatal("ValueError", std::string("Unknown format code '") + type +
                          "' for object of type '" + object + "'");
}

// Float with precision in a type-less format (format(x, '.4')). Similar to 'g'
// but for fixed-point notation with no fractional digits
// appends ".0", and the exponent threshold is one smaller (decpt > precision -
// 1).
inline Str FormatShortest(double a, int64_t precision, bool alt) {
  if (precision == 0) precision = 1;
  char buffer[512];
  std::snprintf(buffer, sizeof buffer, "%.*e", static_cast<int>(precision - 1),
                a);
  const char* e = std::strchr(buffer, 'e');
  const int decpt = (a == 0 ? 0 : std::atoi(e + 1)) + 1;
  const bool use_exp = decpt <= -4 || decpt > precision - 1;
  char out[512];
  if (use_exp) {
    std::snprintf(out, sizeof out, alt ? "%#.*e" : "%.*e",
                  static_cast<int>(precision - 1), a);
    Str s = out;
    if (!alt) {  // drop trailing zeros in the mantissa
      const size_t pos = s.find('e');
      Str mant = s.substr(0, pos);
      if (mant.find('.') != Str::npos) {
        while (mant.back() == '0') mant.pop_back();
        if (mant.back() == '.') mant.pop_back();
      }
      s = mant + s.substr(pos);
    }
    return s;
  }
  const int digits_after = static_cast<int>(precision) - decpt;
  std::snprintf(out, sizeof out, "%.*f", digits_after > 0 ? digits_after : 0,
                a);
  Str s = out;
  if (!alt && s.find('.') != Str::npos) {
    while (s.back() == '0') s.pop_back();
    if (s.back() == '.') s.push_back('0');
  } else if (s.find('.') == Str::npos) {
    s += ".0";
  }
  return s;
}

inline Str FormatDouble(double x, const FormatSpec& f) {
  char type = f.type;
  const bool negative = std::signbit(x);
  Str body;
  if (std::isnan(x) || std::isinf(x)) {
    body = std::isnan(x) ? "nan" : "inf";
    if (type == 'E' || type == 'F' || type == 'G') {
      for (char& c : body) c = static_cast<char>(std::toupper(c));
    }
    FormatSpec g = f;
    g.zero = false;
    return PadFormatted(g, SignString(f, negative && !std::isnan(x)), body,
                        '>');
  }
  double a = std::fabs(x);
  if (type == 0 && f.precision < 0) {
    body = Repr(a);
  } else if (type == 0) {
    body = FormatShortest(a, f.precision, f.alt);
  } else {
    if (type == 'n') type = 'g';
    int64_t precision = f.precision < 0 ? 6 : f.precision;
    if (type == '%') a *= 100;
    const std::string conv = std::string("%") + (f.alt ? "#" : "") + ".*" +
                             (type == '%' ? 'f' : type);
    char buffer[512];
    int len = std::snprintf(buffer, sizeof buffer, conv.c_str(),
                            static_cast<int>(precision), a);
    body.assign(buffer, len > 0 ? len : 0);
    if (type == '%') body += '%';
  }
  bool negative_out = negative;
  if (!f.neg_zero &&
      negative) {  // z: drop the sign when the rounded result is 0
    bool zero = true;
    for (char c : body) {
      if (c == 'e' || c == 'E' || c == '%') break;
      if (c >= '1' && c <= '9') {
        zero = false;
        break;
      }
    }
    if (zero) negative_out = false;
  }
  return PadFormatted(f, SignString(f, negative_out), body, '>');
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
// Formatting arbitrary-precision integers (digits come from Int::to_string)
inline Str FormatInt(const Int& x, const FormatSpec& f) {
  switch (f.type) {
    case 0:
    case 'd':
    case 'b':
    case 'o':
    case 'x':
    case 'X':
    case 'n':
      break;
    case 'e':
    case 'E':
    case 'f':
    case 'F':
    case 'g':
    case 'G':
    case '%':
      return FormatDouble(static_cast<double>(x), f);
    default:
      UnknownFormatCode(f.type, "int");
  }
  if (f.precision >= 0)
    BadFormat("Precision not allowed in integer format specifier");
  const bool negative = x.Sign() < 0;
  int base = f.type == 'b'                      ? 2
             : f.type == 'o'                    ? 8
             : (f.type == 'x' || f.type == 'X') ? 16
                                                : 10;
  Str digits = rt::Abs(x).ToString(base);
  if (f.type == 'X') {
    for (char& c : digits)
      c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
  }
  Str prefix = SignString(f, negative);
  if (f.alt && base != 10) {
    prefix += f.type == 'b'   ? "0b"
              : f.type == 'o' ? "0o"
              : f.type == 'X' ? "0X"
                              : "0x";
  }
  return PadFormatted(f, prefix, digits, '>');
}
#endif

inline Str FormatInt(int64_t x, const FormatSpec& f) {
  switch (f.type) {
    case 0:
    case 'd':
    case 'b':
    case 'o':
    case 'x':
    case 'X':
    case 'n':
      break;
    case 'e':
    case 'E':
    case 'f':
    case 'F':
    case 'g':
    case 'G':
    case '%':
      return FormatDouble(static_cast<double>(x), f);
    default:
      UnknownFormatCode(f.type, "int");
  }
  if (f.precision >= 0)
    BadFormat("Precision not allowed in integer format specifier");
  const bool negative = x < 0;
  uint64_t u =
      negative ? 0 - static_cast<uint64_t>(x) : static_cast<uint64_t>(x);
  int base = f.type == 'b'                      ? 2
             : f.type == 'o'                    ? 8
             : (f.type == 'x' || f.type == 'X') ? 16
                                                : 10;
  Str digits;
  do {
    int d = static_cast<int>(u % base);
    digits += static_cast<char>(d < 10 ? '0' + d
                                       : (f.type == 'X' ? 'A' : 'a') + d - 10);
    u /= base;
  } while (u != 0);
  std::reverse(digits.begin(), digits.end());
  Str prefix = SignString(f, negative);
  if (f.alt && base != 10) {
    prefix += f.type == 'b'   ? "0b"
              : f.type == 'o' ? "0o"
              : f.type == 'X' ? "0X"
                              : "0x";
  }
  return PadFormatted(f, prefix, digits, '>');
}

inline Str FormatStr(const Str& x, const FormatSpec& f) {
  if (f.type != 0 && f.type != 's') UnknownFormatCode(f.type, "str");
  if (f.sign != '-') BadFormat("Sign not allowed in string format specifier");
  if (f.alt)
    BadFormat("Alternate form (#) not allowed in string format specifier");
  if (f.align == '=')
    BadFormat("'=' alignment not allowed in string format specifier");
  Str body =
      f.precision >= 0 ? x.substr(0, static_cast<size_t>(f.precision)) : x;
  FormatSpec g = f;
  g.grouping = 0;
  if (g.zero && g.align == 0) {  // "{:05}" on a str pads with '0' on the left
                                 // side... of the value
    g.align = '<';
    g.fill = '0';
  }
  return PadFormatted(g, "", body, '<');
}

// Complex formatting is defined in complex_format.h.
Str FormatComplex(const Complex& value, const FormatSpec& f);

template <typename T>
Str Format(const T& value, const Str& spec) {
  if (spec.empty()) return ToStr(value);
  const FormatSpec f = ParseFormatSpec(spec);
  if constexpr (std::is_same_v<T, bool> || std::is_same_v<T, Bool8>) {
    return FormatInt(static_cast<int64_t>(static_cast<bool>(value)), f);
  } else if constexpr (std::is_same_v<T, Int>) {
    return FormatInt(value, f);
  } else if constexpr (std::is_same_v<T, Complex>) {
    return FormatComplex(value, f);
  } else if constexpr (std::is_integral_v<T>) {
    return FormatInt(static_cast<int64_t>(value), f);
  } else if constexpr (std::is_floating_point_v<T>) {
    switch (f.type) {
      case 0:
      case 'e':
      case 'E':
      case 'f':
      case 'F':
      case 'g':
      case 'G':
      case 'n':
      case '%':
        return FormatDouble(value, f);
      default:
        UnknownFormatCode(f.type, "float");
    }
  } else {
    return FormatStr(value, f);
  }
}

// Build a % format spec at runtime when width or precision is * (e.g. "%-*d"),
// A negative width means left alignment with the absolute width; a negative
// precision means 0.
inline Str PercentSpec(const Str& flags, char type, bool width_given,
                       int64_t width, bool prec_given, int64_t prec) {
  const auto has = [&](char c) { return flags.find(c) != Str::npos; };
  bool left = has('-');
  if (width_given && width < 0) {
    left = true;
    width = -width;
  }
  if (prec_given && prec < 0) prec = 0;
  const bool numeric = Str("diouxXeEfFgG").find(type) != Str::npos;
  const bool text = type == 's' || type == 'r' || type == 'c';
  Str spec;
  if (left)
    spec += '<';
  else if (text)
    spec += '>';
  if (has('+') && numeric)
    spec += '+';
  else if (has(' ') && numeric)
    spec += ' ';
  if (has('#')) spec += '#';
  if (has('0') && !left && numeric) spec += '0';
  if (width_given) spec += std::to_string(width);
  if (prec_given) spec += "." + std::to_string(prec);
  if (type == 'i' || type == 'u')
    spec += 'd';
  else if (!text)
    spec += type;
  return spec;
}

// ascii(x): replace non-ASCII characters in repr(x) with \xNN, \uNNNN, or
// \UNNNNNNNN (the argument is a UTF-8 repr).
inline Str Ascii(const Str& repr) {
  static const char kHex[] = "0123456789abcdef";
  Str out;
  const auto* p = reinterpret_cast<const unsigned char*>(repr.data());
  const size_t n = repr.size();
  for (size_t i = 0; i < n;) {
    const unsigned char c = p[i];
    if (c < 0x80) {
      out += static_cast<char>(c);
      ++i;
      continue;
    }
    int len = (c & 0xE0) == 0xC0   ? 2
              : (c & 0xF0) == 0xE0 ? 3
              : (c & 0xF8) == 0xF0 ? 4
                                   : 1;
    if (i + static_cast<size_t>(len) > n) len = 1;
    int64_t cp = len == 1 ? c : (c & (0xFF >> (len + 1)));
    for (int k = 1; k < len; ++k) cp = (cp << 6) | (p[i + k] & 0x3F);
    i += static_cast<size_t>(len);
    const int digits = cp < 0x100 ? 2 : cp < 0x10000 ? 4 : 8;
    out += cp < 0x100 ? "\\x" : cp < 0x10000 ? "\\u" : "\\U";
    for (int shift = (digits - 1) * 4; shift >= 0; shift -= 4)
      out += kHex[(cp >> shift) & 15];
  }
  return out;
}

// bin(), oct(), hex()
inline Str ToBase(const Int& x, int base, const char* prefix) {
  FormatSpec f;
  f.type = base == 2 ? 'b' : base == 8 ? 'o' : 'x';
  f.alt = true;
  (void)prefix;
  return FormatInt(x, f);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_FORMAT_H_
