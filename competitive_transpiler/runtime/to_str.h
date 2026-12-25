// ---------------------------------------------------------------------------
// String conversion

// The shortest representation that round-trips, in Python's format.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_TO_STR_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_TO_STR_H_
#include "prelude.h"
#include "truth.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

inline std::string FloatRepr(double x) {
  if (std::isnan(x)) return "nan";
  if (std::isinf(x)) return x < 0 ? "-inf" : "inf";
  if (x == 0.0) return std::signbit(x) ? "-0.0" : "0.0";
  char buf[64];
  auto res =
      std::to_chars(buf, buf + sizeof buf, x, std::chars_format::scientific);
  std::string s(buf, res.ptr);
  const bool negative = s[0] == '-';
  if (negative) s.erase(0, 1);
  const size_t epos = s.find('e');
  const int exp10 = std::atoi(s.c_str() + epos + 1);
  std::string digits;
  for (size_t i = 0; i < epos; ++i) {
    if (s[i] != '.') digits += s[i];
  }
  const int decpt = exp10 + 1;
  const int ndigits = static_cast<int>(digits.size());
  std::string out;
  if (decpt > 16 || decpt <= -4) {
    out += digits[0];
    if (ndigits > 1) {
      out += '.';
      out += digits.substr(1);
    }
    const int e = decpt - 1;
    out += 'e';
    out += e < 0 ? '-' : '+';
    const int abs_e = e < 0 ? -e : e;
    if (abs_e < 10) out += '0';
    out += std::to_string(abs_e);
  } else if (decpt <= 0) {
    out = "0." + std::string(static_cast<size_t>(-decpt), '0') + digits;
  } else if (decpt >= ndigits) {
    out =
        digits + std::string(static_cast<size_t>(decpt - ndigits), '0') + ".0";
  } else {
    out = digits.substr(0, static_cast<size_t>(decpt)) + "." +
          digits.substr(static_cast<size_t>(decpt));
  }
  return negative ? "-" + out : out;
}

// One part of a complex value in repr/str form: FloatRepr of the absolute
// value with a trailing ".0" removed ("1.0" -> "1", "-0.0" -> "0" with
// negative set). NaN is never negative.
inline std::string ComplexPartRepr(double value, bool& negative) {
  negative = std::signbit(value) && !std::isnan(value);
  std::string body = FloatRepr(std::fabs(value));
  if (body.size() >= 2 && body.compare(body.size() - 2, 2, ".0") == 0) {
    body.erase(body.size() - 2);
  }
  return body;
}

// str(complex) and repr(complex) are identical. The real part is omitted
// when it is +0.0; otherwise the value is parenthesized.
inline std::string ComplexString(const Complex& value) {
  bool real_negative = false;
  bool imag_negative = false;
  const std::string real_body = ComplexPartRepr(value.real(), real_negative);
  const std::string imag_body = ComplexPartRepr(value.imag(), imag_negative);
  if (value.real() == 0.0 && !std::signbit(value.real())) {
    return std::string(imag_negative ? "-" : "") + imag_body + "j";
  }
  return "(" + std::string(real_negative ? "-" : "") + real_body +
         (imag_negative ? "-" : "+") + imag_body + "j)";
}

inline std::string ToStr(int64_t value) { return std::to_string(value); }
inline std::string ToStr(double value) { return FloatRepr(value); }
inline std::string ToStr(const Complex& value) { return ComplexString(value); }
inline std::string ToStr(bool value) { return value ? "True" : "False"; }
inline std::string ToStr(const Bool8& value) {
  return static_cast<bool>(value) ? "True" : "False";
}
inline std::string ToStr(const std::string& value) { return value; }
inline std::string ToStr(const NoneType&) { return "None"; }

inline std::string Repr(int64_t value) { return std::to_string(value); }
inline std::string Repr(double value) { return FloatRepr(value); }
inline std::string Repr(const Complex& value) { return ComplexString(value); }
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

template <typename T>
std::string Repr(const List<T>& value) {
  std::string out = "[";
  bool first = true;
  for (const auto& v : value.vec()) {
    if (!first) out += ", ";
    first = false;
    out += Repr(v);
  }
  return out + "]";
}

// The name of the default factory, for repr(defaultdict).
template <typename T>
const char* FactoryName(const T*) {
  return "object";
}  // other types are never factories
inline const char* FactoryName(const Int*) { return "int"; }
inline const char* FactoryName(const double*) { return "float"; }
inline const char* FactoryName(const Complex*) { return "complex"; }
inline const char* FactoryName(const bool*) { return "bool"; }
inline const char* FactoryName(const Str*) { return "str"; }
template <typename T>
const char* FactoryName(const List<T>*) {
  return "list";
}
template <typename T>
const char* FactoryName(const Set<T>*) {
  return "set";
}
template <typename K, typename V>
const char* FactoryName(const Dict<K, V>*) {
  return "dict";
}

template <typename K, typename V>
std::string Repr(const Dict<K, V>& value) {
  std::vector<const typename Dict<K, V>::Entry*> entries;
  value.ForEach(
      [&](const typename Dict<K, V>::Entry& e) { entries.push_back(&e); });
  if constexpr (std::is_same_v<V, Int>) {
    if (value.Mode() == 2) {  // Counter: most common first
      std::stable_sort(
          entries.begin(), entries.end(),
          [](const auto* a, const auto* b) { return a->second > b->second; });
      if (entries.empty()) return "Counter()";
    }
  }
  std::string out = "{";
  bool first = true;
  for (const auto* e : entries) {
    if (!first) out += ", ";
    first = false;
    out += Repr(e->first) + ": " + Repr(e->second);
  }
  out += "}";
  if (value.Mode() == 1) {
    return std::string("defaultdict(<class '") +
           FactoryName(static_cast<const V*>(nullptr)) + "'>, " + out + ")";
  }
  if (value.Mode() == 2) return "Counter(" + out + ")";
  return out;
}

template <typename T>
std::string Repr(const Set<T>& value) {
  if (value.size() == 0) return "set()";
  std::string out = "{";
  bool first = true;
  value.ForEach([&](const T& v) {
    if (!first) out += ", ";
    first = false;
    out += Repr(v);
  });
  return out + "}";
}

template <typename Tuple, size_t... I>
std::string TupleRepr(const Tuple& value, std::index_sequence<I...>) {
  std::string out = "(";
  bool first = true;
  ((out += (first ? "" : ", "), first = false, out += Repr(std::get<I>(value))),
   ...);
  if (sizeof...(I) == 1) out += ",";
  return out + ")";
}

template <typename... Ts>
std::string Repr(const std::tuple<Ts...>& value) {
  return TupleRepr(value, std::index_sequence_for<Ts...>());
}

template <typename T>
std::string ToStr(const List<T>& value) {
  return Repr(value);
}
template <typename K, typename V>
std::string ToStr(const Dict<K, V>& value) {
  return Repr(value);
}
template <typename T>
std::string ToStr(const Set<T>& value) {
  return Repr(value);
}
template <typename... Ts>
std::string ToStr(const std::tuple<Ts...>& value) {
  return Repr(value);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_TO_STR_H_
