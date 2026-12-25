// ---------------------------------------------------------------------------
// bytes: a string of bytes. It derives from std::string, so the string
// functions take it; results that are bytes are wrapped back (Bytes(...)). b[i]
// and iteration give ints, and the repr is b'...'.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_BYTES_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_BYTES_H_
#include "prelude.h"
#include "conversion.h"
#include "dict.h"
#include "list.h"
#include "io.h"
#include "iterators.h"
#include "to_int.h"
#include "to_float.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

// A binary view of a standard input stream (sys.stdin.buffer). Its reads use
// the raw bytes of the original standard input, including CRLF and Ctrl-Z.
struct BinaryStream {
  TextStream stream;
  BinaryStream() = default;
  explicit BinaryStream(TextStream s) : stream(std::move(s)) {}
  operator const TextStream&() const { return stream; }
};

inline std::string BytesRepr(const std::string& s) {
  const bool has_single = s.find('\'') != std::string::npos,
             has_double = s.find('"') != std::string::npos;
  const char quote = (has_single && !has_double) ? '"' : '\'';
  std::string out = "b";
  out.push_back(quote);
  for (unsigned char c : s) {
    if (c == static_cast<unsigned char>(quote) || c == '\\') {
      out.push_back('\\');
      out.push_back(static_cast<char>(c));
    } else if (c == '\t') {
      out += "\\t";
    } else if (c == '\n') {
      out += "\\n";
    } else if (c == '\r') {
      out += "\\r";
    } else if (c < 32 || c >= 127) {
      static const char kHex[] = "0123456789abcdef";
      out += "\\x";
      out.push_back(kHex[c >> 4]);
      out.push_back(kHex[c & 15]);
    } else {
      out.push_back(static_cast<char>(c));
    }
  }
  out.push_back(quote);
  return out;
}

struct Bytes : std::string {
  Bytes() = default;
  Bytes(const std::string& s)
      : std::string(s) {
  }  // NOLINT: the string functions' results become bytes implicitly.
  Bytes(std::string&& s) : std::string(std::move(s)) {}  // NOLINT
  Bytes(const char* s, size_t n) : std::string(s, n) {}
};

inline std::string ToStr(const Bytes& b) { return BytesRepr(b); }
inline std::string Repr(const Bytes& b) { return BytesRepr(b); }

template <>
struct Hasher<Bytes> {
  size_t operator()(const Bytes& b) const {
    return std::hash<std::string>()(b);
  }
};

inline bool BytesHasByte(const Bytes& b, Idx x) {
  if (x < 0 || x > 255) Fatal("ValueError", "byte must be in range(0, 256)");
  return b.find(static_cast<char>(x)) != std::string::npos;
}

inline int64_t ByteAt(const Bytes& b, Idx i) {
  const int64_t n = static_cast<int64_t>(b.size());
  if (i < 0) i += n;
  if (i < 0 || i >= n) Fatal("IndexError", "index out of range");
  return static_cast<unsigned char>(b[static_cast<size_t>(i)]);
}

inline List<Int> BytesToList(const Bytes& b) {
  List<Int> result;
  for (unsigned char c : b) result.vec().push_back(c);
  return result;
}

inline List<Int> AsList(const Bytes& b) {
  return BytesToList(b);
}  // list(b), set(b), ...: the ints

inline List<Bytes> BytesList(const List<Str>& parts) {
  List<Bytes> result;
  for (const auto& p : parts.vec()) result.vec().push_back(Bytes(p));
  return result;
}

inline List<Bytes> AsList(const BinaryStream& stream) {
  return BytesList(StreamReadlines(stream.stream));
}

inline Bytes BytesJoin(const Bytes& sep, const List<Bytes>& parts) {
  std::string out;
  bool first = true;
  for (const auto& p : parts.vec()) {
    if (!first) out += sep;
    out += p;
    first = false;
  }
  return Bytes(out);
}

inline std::string BytesHex(const Bytes& b) {
  static const char kHex[] = "0123456789abcdef";
  std::string out;
  for (unsigned char c : b) {
    out.push_back(kHex[c >> 4]);
    out.push_back(kHex[c & 15]);
  }
  return out;
}

inline Int BytesToInt(const Bytes& b) {
  int64_t value;
  if (TryParsePlainInt(std::string_view(b.data(), b.size()), &value))
    return value;
  Str digits(b);
  size_t i = 0;
  while (i < digits.size() &&
         (digits[i] == ' ' || (digits[i] >= 9 && digits[i] <= 13)))
    ++i;
  const Str stripped = Strip(digits);
  bool ok = !stripped.empty();
  size_t k = (stripped.size() > 0 && (stripped[0] == '+' || stripped[0] == '-'))
                 ? 1
                 : 0;
  ok = ok && k < stripped.size();
  for (size_t j = k; ok && j < stripped.size(); ++j) {
    if (stripped[j] == '_') {
      ok = j > k && j + 1 < stripped.size() && stripped[j - 1] >= '0' &&
           stripped[j - 1] <= '9' && stripped[j + 1] >= '0' &&
           stripped[j + 1] <= '9';
    } else {
      ok = stripped[j] >= '0' && stripped[j] <= '9';
    }
  }
  if (!ok)
    Fatal("ValueError",
          "invalid literal for int() with base 10: " + BytesRepr(b));
  return StrToInt(stripped);
}
inline Int TextToInt(const Bytes& b) { return BytesToInt(b); }
inline Int ToInt(const Bytes& b) { return BytesToInt(b); }
inline Int ToIntBase(const Bytes& b, Idx base) {
  return ToIntBase(static_cast<const std::string&>(b), base);
}
inline double BytesToFloat(const Bytes& b) { return StrToFloat(Str(b)); }
inline double ToFloat(const Bytes& b) { return BytesToFloat(b); }

// bytes(): bytes(), bytes(n), bytes(bytes), bytes(sequence of ints), bytes(str,
// encoding)
inline Bytes BytesOf() { return Bytes(); }

inline Bytes BytesOf(Idx n) {
  if (n < 0) Fatal("ValueError", "negative count");
  return Bytes(std::string(static_cast<size_t>(n), '\0'));
}

inline Bytes BytesOf(const Bytes& b) { return b; }

template <typename T>
Bytes BytesOf(const List<T>& items) {
  std::string out;
  for (const auto& x : items.vec()) {
    const auto v = static_cast<int64_t>(x);
    if (v < 0 || v > 255) Fatal("ValueError", "bytes must be in range(0, 256)");
    out.push_back(static_cast<char>(v));
  }
  return Bytes(out);
}

inline Bytes BytesOf(const std::string& s, const std::string& encoding) {
  const bool ascii = encoding == "ascii" || encoding == "us-ascii";
  if (!ascii && encoding != "utf-8" && encoding != "utf8" &&
      encoding != "latin-1" && encoding != "latin1") {
    Fatal("LookupError", "unknown encoding: " + encoding);
  }
  for (unsigned char c : s) {
    if (ascii && c >= 0x80)
      Fatal("UnicodeEncodeError",
            "'ascii' codec can't encode a non-ASCII character");
  }
  return Bytes(s);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_BYTES_H_
