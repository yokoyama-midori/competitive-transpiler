// ---------------------------------------------------------------------------
// array.array: C++ keeps it as a list (rt::List<Int> or rt::List<double>); the
// converter checks the type code and keeps the array type apart from the list
// type. The elements are range-checked against the type code when the array is
// built (like CPython's OverflowError); a later assignment of an out-of-range
// value is not checked.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_44_ARRAY_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_44_ARRAY_H_
#include "00_prelude.h"
#include "32_exceptions.h"
#include "31_bytes.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

inline void ArrayCheck(char tc, Idx v) {
  auto over = [&](const char* msg) { Fatal("OverflowError", msg); };
  switch (tc) {
    case 'b':
      if (v > 127) over("signed char is greater than maximum");
      if (v < -128) over("signed char is less than minimum");
      break;
    case 'B':
      if (v > 255) over("unsigned byte integer is greater than maximum");
      if (v < 0) over("unsigned byte integer is less than minimum");
      break;
    case 'h':
      if (v > 32767) over("signed short integer is greater than maximum");
      if (v < -32768) over("signed short integer is less than minimum");
      break;
    case 'H':
      if (v > 65535) over("unsigned short is greater than maximum");
      if (v < 0) over("unsigned short is less than minimum");
      break;
    case 'i':
      if (v > INT32_MAX) over("signed integer is greater than maximum");
      if (v < INT32_MIN) over("signed integer is less than minimum");
      break;
    case 'I':
      if (v > static_cast<int64_t>(UINT32_MAX))
        over("unsigned int is greater than maximum");
      if (v < 0) over("can't convert negative value to unsigned int");
      break;
    case 'L':
      if (v < 0) over("can't convert negative value to unsigned int");
      break;
    case 'Q':
      if (v < 0) over("can't convert negative int to unsigned");
      break;
    default:  // 'l' and 'q' are 64-bit signed: every int64 value fits
      break;
  }
}

template <typename R>
R ArrayNew(const std::string&) {
  return R();
}

template <typename R, typename L>
R ArrayNew(const L& init, const std::string& typecode) {
  R out;
  const char tc = typecode[0];
  for (const auto& x : init.vec()) {
    if constexpr (std::is_same_v<R, List<double>>) {
      out.vec().push_back(static_cast<double>(x));
    } else {
      const auto v = static_cast<int64_t>(x);
      ArrayCheck(tc, v);
      out.vec().push_back(v);
    }
  }
  return out;
}

// ---------------------------------------------------------------------------
// bytearray: an array of type code 'B' that also has decode and hex. It is a
// rt::List<Int>; the values are checked when the bytearray is built
// (ValueError), but not by a later assignment.

inline void ByteArrayCheck(Idx v) {
  if (v < 0 || v > 255) Fatal("ValueError", "byte must be in range(0, 256)");
}

inline List<Int> ByteArrayOf() { return List<Int>(); }

inline List<Int> ByteArrayOf(Idx n) {
  if (n < 0) Fatal("ValueError", "negative count");
  List<Int> out;
  out.vec().assign(static_cast<size_t>(n), 0);
  return out;
}

inline List<Int> ByteArrayOf(const Bytes& b) {
  List<Int> out;
  for (unsigned char c : b) out.vec().push_back(c);
  return out;
}

template <typename T>
List<Int> ByteArrayOf(const List<T>& items) {
  List<Int> out;
  for (const auto& x : items.vec()) {
    const auto v = static_cast<int64_t>(x);
    ByteArrayCheck(v);
    out.vec().push_back(v);
  }
  return out;
}

inline List<Int> ByteArrayOf(const Str& s, const Str& encoding) {
  const bool ascii = encoding == "ascii" || encoding == "us-ascii";
  if (!ascii && encoding != "utf-8" && encoding != "utf8" &&
      encoding != "latin-1" && encoding != "latin1") {
    Fatal("LookupError", "unknown encoding: " + encoding);
  }
  List<Int> out;
  for (unsigned char c : s) {
    if (ascii && c >= 0x80)
      Fatal("UnicodeEncodeError",
            "'ascii' codec can't encode a non-ASCII character");
    out.vec().push_back(c);
  }
  return out;
}

inline Str ByteArrayDecode(const List<Int>& a, const Str& encoding = "utf-8") {
  Str out;
  const bool ascii = encoding == "ascii" || encoding == "us-ascii";
  for (const Int& v_ : a.vec()) {
    const int64_t v = IdxOf(v_);  // byte value (0..255)
    if (ascii && v >= 0x80)
      Fatal("UnicodeDecodeError",
            "'ascii' codec can't decode a byte: ordinal not in range(128)");
    out.push_back(static_cast<char>(v));
  }
  return out;
}

inline Str ByteArrayHex(const List<Int>& a) {
  static const char kHex[] = "0123456789abcdef";
  Str out;
  for (const Int& v_ : a.vec()) {
    const int64_t v = IdxOf(v_);  // byte value (0..255)
    out.push_back(kHex[(v >> 4) & 15]);
    out.push_back(kHex[v & 15]);
  }
  return out;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_44_ARRAY_H_
