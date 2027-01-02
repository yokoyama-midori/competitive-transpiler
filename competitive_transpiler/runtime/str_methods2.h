// ---------------------------------------------------------------------------
// str methods (extended)

#ifndef COMPETITIVE_TRANSPILER_RUNTIME_STR_METHODS2_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_STR_METHODS2_H_
#include <variant>
#include "prelude.h"
#include "charord.h"
#include "conversion.h"
#include "exceptions.h"
#include "int_arith.h"
#include "vtuple.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

inline void ClampRange(Idx n, std::optional<int64_t> start,
                       std::optional<int64_t> end, int64_t* s, int64_t* e) {
  const auto offset = [n](int64_t index) {
    return index < 0 ? std::max<int64_t>(0, n + index) : index;
  };
  // Retain an out-of-range start so even an empty needle cannot match there.
  *s = offset(start.value_or(0));
  *e = std::min<int64_t>(n, offset(end.value_or(n)));
}

using OptInt = std::optional<int64_t>;

inline int64_t StrFind(const Str& s, const Str& sub, OptInt start, OptInt end) {
  int64_t st, en;
  ClampRange(static_cast<int64_t>(s.size()), start, end, &st, &en);
  const int64_t m = static_cast<int64_t>(sub.size());
  if (en - st < m) return -1;
  const size_t pos = s.find(sub, static_cast<size_t>(st));
  if (pos == std::string::npos || static_cast<int64_t>(pos) + m > en) return -1;
  return static_cast<int64_t>(pos);
}

inline int64_t StrRFind(const Str& s, const Str& sub, OptInt start,
                        OptInt end) {
  int64_t st, en;
  ClampRange(static_cast<int64_t>(s.size()), start, end, &st, &en);
  const int64_t m = static_cast<int64_t>(sub.size());
  if (en - st < m) return -1;
  const size_t pos = s.rfind(sub, static_cast<size_t>(en - m));
  if (pos == std::string::npos || static_cast<int64_t>(pos) < st) return -1;
  return static_cast<int64_t>(pos);
}

inline int64_t StrIndex(const Str& s, const Str& sub, OptInt start,
                        OptInt end) {
  const int64_t i = StrFind(s, sub, start, end);
  if (i < 0) Fatal("ValueError", "substring not found");
  return i;
}

inline int64_t StrRIndex(const Str& s, const Str& sub, OptInt start,
                         OptInt end) {
  const int64_t i = StrRFind(s, sub, start, end);
  if (i < 0) Fatal("ValueError", "substring not found");
  return i;
}

inline int64_t StrCount(const Str& s, const Str& sub, OptInt start,
                        OptInt end) {
  int64_t st, en;
  ClampRange(static_cast<int64_t>(s.size()), start, end, &st, &en);
  const int64_t m = static_cast<int64_t>(sub.size());
  if (en - st < m) return 0;
  if (m == 0) return en - st + 1;
  int64_t count = 0;
  size_t i = static_cast<size_t>(st);
  while (true) {
    const size_t j = s.find(sub, i);
    if (j == std::string::npos || static_cast<int64_t>(j) + m > en) break;
    ++count;
    i = j + static_cast<size_t>(m);
  }
  return count;
}

inline bool StrStartsWith(const Str& s, const Str& prefix, OptInt start,
                          OptInt end) {
  int64_t st, en;
  ClampRange(static_cast<int64_t>(s.size()), start, end, &st, &en);
  const int64_t m = static_cast<int64_t>(prefix.size());
  if (en - st < m) return false;
  return s.compare(static_cast<size_t>(st), static_cast<size_t>(m), prefix) ==
         0;
}

inline bool StrEndsWith(const Str& s, const Str& suffix, OptInt start,
                        OptInt end) {
  int64_t st, en;
  ClampRange(static_cast<int64_t>(s.size()), start, end, &st, &en);
  const int64_t m = static_cast<int64_t>(suffix.size());
  if (en - st < m) return false;
  return s.compare(static_cast<size_t>(en - m), static_cast<size_t>(m),
                   suffix) == 0;
}

inline List<Str> AsStrList(const List<Str>& list) { return list; }
inline List<Str> AsStrList(const VTuple<Str>& t) {
  List<Str> result;
  result.vec().assign(t.vec().begin(), t.vec().end());
  return result;
}
template <typename... Ts>
List<Str> AsStrList(const std::tuple<Ts...>& t) {
  List<Str> result;
  std::apply([&](const auto&... xs) { (result.vec().push_back(xs), ...); }, t);
  return result;
}

inline bool StrStartsWithAny(const Str& s, const List<Str>& prefixes,
                             OptInt start, OptInt end) {
  for (const auto& p : prefixes.vec()) {
    if (StrStartsWith(s, p, start, end)) return true;
  }
  return false;
}

inline bool StrEndsWithAny(const Str& s, const List<Str>& suffixes,
                           OptInt start, OptInt end) {
  for (const auto& p : suffixes.vec()) {
    if (StrEndsWith(s, p, start, end)) return true;
  }
  return false;
}

// strip(chars) / lstrip(chars) / rstrip(chars); mode 0 = both, 1 = left, 2 =
// right.
inline Str StripChars(const Str& s, const std::optional<Str>& chars, int mode) {
  if (!chars) return mode == 0 ? Strip(s) : mode == 1 ? LStrip(s) : RStrip(s);
  size_t b = 0;
  size_t e = s.size();
  if (mode != 2) {
    while (b < e && chars->find(s[b]) != std::string::npos) ++b;
  }
  if (mode != 1) {
    while (e > b && chars->find(s[e - 1]) != std::string::npos) --e;
  }
  return s.substr(b, e - b);
}

// split(sep, maxsplit) with an explicit separator or whitespace (sep = None).
template <typename Part>
List<Part> SplitNAs(const Str& s, const std::optional<Str>& sep, Idx maxsplit) {
  List<Part> result;
  const size_t n = s.size();
  if (!sep) {
    size_t i = 0;
    int64_t count = 0;
    while (true) {
      while (i < n && IsSpace(s[i])) ++i;
      if (i >= n) break;
      if (maxsplit >= 0 && count == maxsplit) {
        result.vec().emplace_back(s.data() + i, n - i);
        break;
      }
      size_t j = i;
      while (j < n && !IsSpace(s[j])) ++j;
      result.vec().emplace_back(s.data() + i, j - i);
      ++count;
      i = j;
    }
    return result;
  }
  if (sep->empty()) Fatal("ValueError", "empty separator");
  size_t i = 0;
  int64_t count = 0;
  while (true) {
    const size_t j = (maxsplit >= 0 && count >= maxsplit) ? std::string::npos
                                                          : s.find(*sep, i);
    if (j == std::string::npos) {
      result.vec().emplace_back(s.data() + i, n - i);
      break;
    }
    result.vec().emplace_back(s.data() + i, j - i);
    ++count;
    i = j + sep->size();
  }
  return result;
}

inline List<Str> SplitN(const Str& s, const std::optional<Str>& sep,
                        Idx maxsplit) {
  return SplitNAs<Str>(s, sep, maxsplit);
}

template <typename Part>
List<Part> RSplitNAs(const Str& s, const std::optional<Str>& sep,
                     Idx maxsplit) {
  std::vector<Part> parts;
  if (!sep) {
    size_t j = s.size();
    int64_t count = 0;
    while (true) {
      while (j > 0 && IsSpace(s[j - 1])) --j;
      if (j == 0) break;
      if (maxsplit >= 0 && count == maxsplit) {
        parts.emplace_back(s.data(), j);
        break;
      }
      size_t i = j;
      while (i > 0 && !IsSpace(s[i - 1])) --i;
      parts.emplace_back(s.data() + i, j - i);
      ++count;
      j = i;
    }
  } else {
    if (sep->empty()) Fatal("ValueError", "empty separator");
    size_t end = s.size();
    int64_t count = 0;
    while (true) {
      const size_t pos =
          (maxsplit >= 0 && count >= maxsplit || end < sep->size())
              ? std::string::npos
              : s.rfind(*sep, end - sep->size());
      if (pos == std::string::npos) {
        parts.emplace_back(s.data(), end);
        break;
      }
      parts.emplace_back(s.data() + pos + sep->size(), end - pos - sep->size());
      ++count;
      end = pos;
    }
  }
  List<Part> result;
  result.vec().reserve(parts.size());
  for (auto it = parts.rbegin(); it != parts.rend(); ++it)
    result.vec().push_back(std::move(*it));
  return result;
}

inline List<Str> RSplitN(const Str& s, const std::optional<Str>& sep,
                         Idx maxsplit) {
  return RSplitNAs<Str>(s, sep, maxsplit);
}

template <typename Part, bool BytesMode = false>
List<Part> SplitLinesAs(const Str& s, bool keepends) {
  List<Part> result;
  const size_t n = s.size();
  size_t i = 0;
  while (i < n) {
    size_t j = i;
    while (j < n && s[j] != '\n' && s[j] != '\r' &&
           (BytesMode || (s[j] != '\v' && s[j] != '\f' && s[j] != '\x1c' &&
                          s[j] != '\x1d' && s[j] != '\x1e'))) {
      ++j;
    }
    size_t line_end = j;
    if (j < n) {
      j += (s[j] == '\r' && j + 1 < n && s[j + 1] == '\n') ? 2 : 1;
    }
    result.vec().emplace_back(s.data() + i, (keepends ? j : line_end) - i);
    i = j;
  }
  return result;
}

inline List<Str> SplitLines(const Str& s, bool keepends) {
  return SplitLinesAs<Str>(s, keepends);
}

inline std::tuple<Str, Str, Str> Partition(const Str& s, const Str& sep) {
  if (sep.empty()) Fatal("ValueError", "empty separator");
  const size_t pos = s.find(sep);
  if (pos == std::string::npos) return {s, Str(), Str()};
  return {s.substr(0, pos), sep, s.substr(pos + sep.size())};
}

inline std::tuple<Str, Str, Str> RPartition(const Str& s, const Str& sep) {
  if (sep.empty()) Fatal("ValueError", "empty separator");
  const size_t pos = s.rfind(sep);
  if (pos == std::string::npos) return {Str(), Str(), s};
  return {s.substr(0, pos), sep, s.substr(pos + sep.size())};
}

// replace(old, new, count); count < 0 replaces every occurrence.
inline Str ReplaceN(const Str& s, const Str& from, const Str& to, Idx count) {
  Str result;
  if (from.empty()) {
    for (size_t i = 0; i <= s.size(); ++i) {
      if (count != 0) {
        result += to;
        if (count > 0) --count;
      }
      if (i < s.size()) result += s[i];
    }
    return result;
  }
  size_t i = 0;
  while (true) {
    const size_t j = count == 0 ? std::string::npos : s.find(from, i);
    if (j == std::string::npos) {
      result += s.substr(i);
      break;
    }
    result += s.substr(i, j - i);
    result += to;
    if (count > 0) --count;
    i = j + from.size();
  }
  return result;
}

inline Str ZFill(const Str& s, Idx width) {
  const int64_t n = static_cast<int64_t>(s.size());
  if (n >= width) return s;
  const Str zeros(static_cast<size_t>(width - n), '0');
  if (!s.empty() && (s[0] == '+' || s[0] == '-'))
    return s.substr(0, 1) + zeros + s.substr(1);
  return zeros + s;
}

// rjust (mode 0), ljust (mode 1), center (mode 2)
inline Str Justify(const Str& s, Idx width, const Str& fill, int mode) {
  if (fill.size() != 1)
    Fatal("TypeError", "The fill character must be exactly one character long");
  const int64_t n = static_cast<int64_t>(s.size());
  if (n >= width) return s;
  const int64_t pad = width - n;
  int64_t left = 0;
  if (mode == 0) {
    left = pad;
  } else if (mode == 2) {
    left = pad / 2 + (pad & width & 1);
  }
  return Str(static_cast<size_t>(left), fill[0]) + s +
         Str(static_cast<size_t>(pad - left), fill[0]);
}

inline Str RemovePrefix(const Str& s, const Str& prefix) {
  return s.compare(0, prefix.size(), prefix) == 0 && s.size() >= prefix.size()
             ? s.substr(prefix.size())
             : s;
}

inline Str RemoveSuffix(const Str& s, const Str& suffix) {
  if (suffix.empty() || s.size() < suffix.size()) return s;
  return s.compare(s.size() - suffix.size(), suffix.size(), suffix) == 0
             ? s.substr(0, s.size() - suffix.size())
             : s;
}

inline bool IsAsciiAlpha(char c) {
  return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
}
inline bool IsAsciiUpper(char c) { return c >= 'A' && c <= 'Z'; }
inline bool IsAsciiLower(char c) { return c >= 'a' && c <= 'z'; }
inline char AsciiUpper(char c) {
  return IsAsciiLower(c) ? static_cast<char>(c - 'a' + 'A') : c;
}
inline char AsciiLower(char c) {
  return IsAsciiUpper(c) ? static_cast<char>(c - 'A' + 'a') : c;
}

inline bool IsAlpha(const Str& s) {
  if (s.empty()) return false;
  for (char c : s) {
    if (!IsAsciiAlpha(c)) return false;
  }
  return true;
}

inline bool IsAlnum(const Str& s) {
  if (s.empty()) return false;
  for (char c : s) {
    if (!IsAsciiAlpha(c) && !(c >= '0' && c <= '9')) return false;
  }
  return true;
}

inline bool IsAscii(const Str& s) {
  for (char c : s) {
    if (static_cast<unsigned char>(c) >= 128) return false;
  }
  return true;
}

inline bool IsUpper(const Str& s) {
  bool cased = false;
  for (char c : s) {
    if (IsAsciiLower(c)) return false;
    if (IsAsciiUpper(c)) cased = true;
  }
  return cased;
}

inline bool IsLower(const Str& s) {
  bool cased = false;
  for (char c : s) {
    if (IsAsciiUpper(c)) return false;
    if (IsAsciiLower(c)) cased = true;
  }
  return cased;
}

inline bool IsSpaceStr(const Str& s) {
  if (s.empty()) return false;
  for (char c : s) {
    if (!IsSpace(c) && !(c >= 0x1c && c <= 0x1f)) return false;
  }
  return true;
}

inline Str Capitalize(const Str& s) {
  Str r = s;
  for (size_t i = 0; i < r.size(); ++i)
    r[i] = i == 0 ? AsciiUpper(r[i]) : AsciiLower(r[i]);
  return r;
}

inline Str Title(const Str& s) {
  Str r = s;
  bool prev_cased = false;
  for (char& c : r) {
    if (IsAsciiAlpha(c)) {
      c = prev_cased ? AsciiLower(c) : AsciiUpper(c);
      prev_cased = true;
    } else {
      prev_cased = false;
    }
  }
  return r;
}

inline Str SwapCase(const Str& s) {
  Str r = s;
  for (char& c : r) c = IsAsciiUpper(c) ? AsciiLower(c) : AsciiUpper(c);
  return r;
}

template <typename... Ts>
class UnionValue;

// Decodes one UTF-8 code point from p (n bytes available) and stores its
// byte length in width. Invalid bytes are kept as single-byte code points.
inline int64_t TranslateDecode(const unsigned char* p, size_t n,
                               size_t* width) {
  const unsigned char c = p[0];
  if (c < 0x80) {
    *width = 1;
    return c;
  }
  if ((c & 0xE0) == 0xC0 && n >= 2 && (p[1] & 0xC0) == 0x80) {
    *width = 2;
    return ((c & 0x1F) << 6) | (p[1] & 0x3F);
  }
  if ((c & 0xF0) == 0xE0 && n >= 3 && (p[1] & 0xC0) == 0x80 &&
      (p[2] & 0xC0) == 0x80) {
    *width = 3;
    return ((c & 0x0F) << 12) | ((p[1] & 0x3F) << 6) | (p[2] & 0x3F);
  }
  if ((c & 0xF8) == 0xF0 && n >= 4 && (p[1] & 0xC0) == 0x80 &&
      (p[2] & 0xC0) == 0x80 && (p[3] & 0xC0) == 0x80) {
    *width = 4;
    return ((c & 0x07) << 18) | ((p[1] & 0x3F) << 12) | ((p[2] & 0x3F) << 6) |
           (p[3] & 0x3F);
  }
  *width = 1;
  return c;
}

template <typename T, std::enable_if_t<IsInt<T>, int> = 0>
inline Idx TranslateAsIdx(const T& value) {
  if constexpr (std::is_same_v<std::decay_t<T>, Int>) {
    return IdxOf(value);
  } else {
    return static_cast<int64_t>(value);
  }
}

inline void TranslateMapValue(const Str& value, bool* keep, Str* out) {
  *keep = true;
  *out = value;
}

inline void TranslateMapValue(const NoneType&, bool* keep, Str*) {
  *keep = false;
}

template <typename T, std::enable_if_t<IsInt<T>, int> = 0>
inline void TranslateMapValue(const T& value, bool* keep, Str* out) {
  *keep = true;
  *out = Chr(TranslateAsIdx(value));
}

template <typename... Ts>
inline void TranslateMapValue(const UnionValue<Ts...>& value, bool* keep,
                              Str* out) {
  std::visit([&](const auto& v) { TranslateMapValue(v, keep, out); }, value.v);
}

template <typename T>
inline void TranslateMapValue(const std::optional<T>& value, bool* keep,
                              Str* out) {
  if (!value) {
    *keep = false;
  } else {
    TranslateMapValue(*value, keep, out);
  }
}

template <typename T, std::enable_if_t<!IsInt<T>, int> = 0>
inline void TranslateMapValue(const T&, bool*, Str*) {
  Fatal("TypeError", "character mapping must return integer, None or str");
}

inline void TranslateKeyToInt(const Str& key, Int* out) {
  if (key.empty())
    Fatal("ValueError", "string keys in translate table must be of length 1");
  size_t width = 0;
  const int64_t cp = TranslateDecode(
      reinterpret_cast<const unsigned char*>(key.data()), key.size(), &width);
  if (width != key.size())
    Fatal("ValueError", "string keys in translate table must be of length 1");
  *out = Int(cp);
}

template <typename T, std::enable_if_t<IsInt<T>, int> = 0>
inline void TranslateKeyToInt(const T& key, Int* out) {
  if constexpr (std::is_same_v<std::decay_t<T>, Int>) {
    *out = key;
  } else {
    *out = Int(static_cast<int64_t>(key));
  }
}

template <typename... Ts>
inline void TranslateKeyToInt(const UnionValue<Ts...>& key, Int* out) {
  std::visit([&](const auto& k) { TranslateKeyToInt(k, out); }, key.v);
}

template <typename T, std::enable_if_t<!IsInt<T>, int> = 0>
inline void TranslateKeyToInt(const T&, Int*) {
  Fatal("TypeError", "keys in translate table must be strings or integers");
}

// str.maketrans(mapping): converts one-character str keys to ordinals.
template <typename K, typename V>
inline Dict<Int, V> StrMaketrans(const Dict<K, V>& table) {
  Dict<Int, V> result;
  table.ForEach([&](const typename Dict<K, V>::Entry& entry) {
    Int key;
    TranslateKeyToInt(entry.first, &key);
    result.Upsert(key, entry.second) = entry.second;
  });
  return result;
}

// Visits code point pairs of the first two maketrans arguments.
template <typename F>
inline void ForEachMaketransPair(const Str& x, const Str& y, F visit) {
  size_t xi = 0;
  size_t yi = 0;
  while (xi < x.size() && yi < y.size()) {
    size_t xw = 0;
    size_t yw = 0;
    const int64_t xc =
        TranslateDecode(reinterpret_cast<const unsigned char*>(x.data()) + xi,
                        x.size() - xi, &xw);
    const int64_t yc =
        TranslateDecode(reinterpret_cast<const unsigned char*>(y.data()) + yi,
                        y.size() - yi, &yw);
    visit(Int(xc), Int(yc));
    xi += xw;
    yi += yw;
  }
  if (xi != x.size() || yi != y.size())
    Fatal("ValueError",
          "the first two maketrans arguments must have equal length");
}

// str.maketrans(x, y): maps each code point of x to the code point of y.
inline Dict<Int, Int> StrMaketrans(const Str& x, const Str& y) {
  Dict<Int, Int> result;
  ForEachMaketransPair(x, y, [&](const Int& from, const Int& to) {
    result.Upsert(from, to) = to;
  });
  return result;
}

// str.maketrans(x, y, z): maps x to y and maps every code point of z to
// None (deletion).
inline Dict<Int, std::optional<Int>> StrMaketrans(const Str& x, const Str& y,
                                                  const Str& z) {
  Dict<Int, std::optional<Int>> result;
  ForEachMaketransPair(x, y, [&](const Int& from, const Int& to) {
    result.Upsert(from, std::optional<Int>(to)) = to;
  });
  size_t zi = 0;
  while (zi < z.size()) {
    size_t zw = 0;
    const int64_t zc =
        TranslateDecode(reinterpret_cast<const unsigned char*>(z.data()) + zi,
                        z.size() - zi, &zw);
    result.Upsert(Int(zc), std::optional<Int>()) = std::optional<Int>();
    zi += zw;
  }
  return result;
}

// str.translate(table): table maps code points to code points (int), str
// values, or None (deletion). Keys absent from table leave the text unchanged.
template <typename K, typename V>
inline Str StrTranslate(const Str& s, const Dict<K, V>& table) {
  Str result;
  result.reserve(s.size());
  const auto* data = reinterpret_cast<const unsigned char*>(s.data());
  size_t pos = 0;
  while (pos < s.size()) {
    size_t width = 0;
    const int64_t cp = TranslateDecode(data + pos, s.size() - pos, &width);
    const Int key(cp);
    auto* entry = table.Find(key);
    if (entry == nullptr) {
      result.append(s.data() + pos, width);
    } else {
      bool keep = true;
      Str mapped;
      TranslateMapValue(entry->second, &keep, &mapped);
      if (keep) result += mapped;
    }
    pos += width;
  }
  return result;
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_STR_METHODS2_H_
