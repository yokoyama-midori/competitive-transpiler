// ---------------------------------------------------------------------------
// String conversion
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_TO_STR_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_TO_STR_H_
#include "prelude.h"
#include "truth.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

inline std::string ToStr(int64_t value) { return std::to_string(value); }
inline std::string ToStr(bool value) { return value ? "True" : "False"; }
inline std::string ToStr(const Bool8& value) {
  return static_cast<bool>(value) ? "True" : "False";
}
inline std::string ToStr(const std::string& value) { return value; }
inline std::string ToStr(const NoneType&) { return "None"; }

inline std::string Repr(int64_t value) { return std::to_string(value); }
inline std::string Repr(bool value) { return value ? "True" : "False"; }
inline std::string Repr(const Bool8& value) {
  return static_cast<bool>(value) ? "True" : "False";
}
inline std::string Repr(const NoneType&) { return "None"; }

inline std::string Repr(const std::string& s) {
  char quote = '\'';
  if (s.find('\'') != std::string::npos && s.find('"') == std::string::npos) {
    quote = '"';
  }
  std::string out(1, quote);
  for (unsigned char c : s) {
    if (c == static_cast<unsigned char>(quote) || c == '\\') {
      out += '\\';
      out += static_cast<char>(c);
    } else if (c == '\n') {
      out += "\\n";
    } else if (c == '\r') {
      out += "\\r";
    } else if (c == '\t') {
      out += "\\t";
    } else if (c < 0x20 || c == 0x7f) {
      char buf[8];
      std::snprintf(buf, sizeof buf, "\\x%02x", c);
      out += buf;
    } else {
      out += static_cast<char>(c);
    }
  }
  out += quote;
  return out;
}

// The name of the default factory, for repr(defaultdict).
template <typename T>
const char* FactoryName(const T*) {
  return "object";
}  // other types are never factories
inline const char* FactoryName(const Int*) { return "int"; }
inline const char* FactoryName(const double*) { return "float"; }
inline const char* FactoryName(const bool*) { return "bool"; }
inline const char* FactoryName(const Str*) { return "str"; }

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_TO_STR_H_
