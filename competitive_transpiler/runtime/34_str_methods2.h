// ---------------------------------------------------------------------------
// str methods (extended)

#ifndef COMPETITIVE_TRANSPILER_RUNTIME_34_STR_METHODS2_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_34_STR_METHODS2_H_
#include "00_prelude.h"
#include "16_conversion.h"
#include "32_exceptions.h"
#include "21_vtuple.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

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

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_34_STR_METHODS2_H_
