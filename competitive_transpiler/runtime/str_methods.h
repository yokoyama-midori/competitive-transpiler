// ---------------------------------------------------------------------------
// str methods
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_STR_METHODS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_STR_METHODS_H_
#include <cctype>
#include "prelude.h"
#include "conversion.h"
#include "list.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

template <typename Part>
List<Part> SplitAs(const Str& s) {
  List<Part> result;
  size_t i = 0;
  const size_t n = s.size();
  while (i < n && IsSpace(s[i])) ++i;
  if (i == n) return result;
  size_t j = i;
  while (j < n && !IsSpace(s[j])) ++j;
  size_t next = j;
  while (next < n && IsSpace(s[next])) ++next;
  if (next < n) result.vec().reserve(2);
  result.vec().emplace_back(s.data() + i, j - i);
  i = next;
  while (i < n) {
    j = i;
    while (j < n && !IsSpace(s[j])) ++j;
    result.vec().emplace_back(s.data() + i, j - i);
    i = j;
    while (i < n && IsSpace(s[i])) ++i;
  }
  return result;
}

inline List<Str> Split(const Str& s) { return SplitAs<Str>(s); }

inline List<Str> Split(const Str& s, const Str& sep) {
  if (sep.empty()) Fatal("ValueError", "empty separator");
  List<Str> result;
  size_t i = 0;
  while (true) {
    const size_t j = s.find(sep, i);
    if (j == std::string::npos) {
      result.vec().push_back(s.substr(i));
      break;
    }
    result.vec().push_back(s.substr(i, j - i));
    i = j + sep.size();
  }
  return result;
}

inline Str Join(const Str& sep, const List<Str>& parts) {
  Str result;
  bool first = true;
  for (const auto& part : parts.vec()) {
    if (!first) result += sep;
    first = false;
    result += part;
  }
  return result;
}

// Builds a joined string incrementally. The element count is tracked
// separately from the text so len, truthiness, and empty separators match a
// list of strings even when elements are empty.
class JoinBuilder {
 public:
  explicit JoinBuilder(const Str& sep) : sep_(sep) {}

  void Append(const Str& part) {
    if (count_ != 0) data_ += sep_;
    data_ += part;
    ++count_;
  }

  void Extend(const List<Str>& parts) {
    for (const Str& part : parts.vec()) Append(part);
  }

  void Clear() {
    data_.clear();
    count_ = 0;
  }

  int64_t Length() const { return static_cast<int64_t>(count_); }

  bool Truth() const { return count_ != 0; }

  Str Finish() {
    count_ = 0;
    return std::move(data_);
  }

 private:
  Str sep_;
  Str data_;
  size_t count_ = 0;
};

inline bool Truth(const JoinBuilder& value) { return value.Truth(); }

inline int64_t JoinBuilderLen(const JoinBuilder& value) {
  return value.Length();
}

inline Str Upper(Str s) {
  for (auto& c : s)
    c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
  return s;
}

inline Str Lower(Str s) {
  for (auto& c : s)
    c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  return s;
}

inline Str Replace(const Str& s, const Str& from, const Str& to) {
  if (from.empty()) {
    Str result = to;
    for (char c : s) {
      result += c;
      result += to;
    }
    return result;
  }
  Str result;
  size_t i = 0;
  while (true) {
    const size_t j = s.find(from, i);
    if (j == std::string::npos) {
      result += s.substr(i);
      break;
    }
    result += s.substr(i, j - i);
    result += to;
    i = j + from.size();
  }
  return result;
}

inline bool StartsWith(const Str& s, const Str& prefix) {
  return s.size() >= prefix.size() && s.compare(0, prefix.size(), prefix) == 0;
}

inline bool EndsWith(const Str& s, const Str& suffix) {
  return s.size() >= suffix.size() &&
         s.compare(s.size() - suffix.size(), suffix.size(), suffix) == 0;
}

inline int64_t Find(const Str& s, const Str& sub) {
  const size_t pos = s.find(sub);
  return pos == std::string::npos ? -1 : static_cast<int64_t>(pos);
}

inline int64_t Count(const Str& s, const Str& sub) {
  if (sub.empty()) return static_cast<int64_t>(s.size()) + 1;
  int64_t count = 0;
  size_t i = 0;
  while ((i = s.find(sub, i)) != std::string::npos) {
    ++count;
    i += sub.size();
  }
  return count;
}

inline bool IsDigit(const Str& s) {
  if (s.empty()) return false;
  for (char c : s) {
    if (c < '0' || c > '9') return false;
  }
  return true;
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_STR_METHODS_H_
