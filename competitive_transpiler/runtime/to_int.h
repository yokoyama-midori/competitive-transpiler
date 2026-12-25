// ---------------------------------------------------------------------------
// String to integer conversion
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_TO_INT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_TO_INT_H_
#include "prelude.h"
#include "conversion.h"
#include "to_str.h"
#include "io.h"
#include "list.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

inline int64_t IntToInt(Idx x) { return x; }
inline int64_t BoolToInt(bool x) { return x ? 1 : 0; }
inline int64_t BoolToInt(const Bool8& x) {
  return static_cast<bool>(x) ? 1 : 0;
}

inline Int FloatToInt(double x) { return DoubleToInt(x); }

// Parses a plain signed decimal number that fills the whole range and fits
// int64_t. Other spellings go through the general parser.
inline bool TryParsePlainInt(std::string_view text, int64_t* value) {
  if (text.empty()) return false;
  const auto parsed =
      std::from_chars(text.data(), text.data() + text.size(), *value);
  return parsed.ec == std::errc{} && parsed.ptr == text.data() + text.size();
}

inline Int StrToInt(const Str& original) {
#ifndef COMPETITIVE_TRANSPILER_INT_PROMOTE
  int64_t fast_value;
  if (TryParsePlainInt(original, &fast_value)) return fast_value;
#endif
  const Str s = Strip(original);
  size_t i = 0;
  bool negative = false;
  if (i < s.size() && (s[i] == '+' || s[i] == '-')) {
    negative = s[i] == '-';
    ++i;
  }
  Str digits;
  const bool ok = ReadDigits(s, &i, &digits) && i == s.size();
  if (!ok) {
    Fatal("ValueError",
          "invalid literal for int() with base 10: " + Repr(original));
  }
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
  return Int::FromString(negative ? "-" + digits : digits);
#endif
  uint64_t value = 0;
  bool overflow = false;
  for (char c : digits) {
    const uint64_t d = static_cast<uint64_t>(c - '0');
    if (value > (UINT64_MAX - d) / 10) overflow = true;
    value = value * 10 + d;
  }
  if (value > (negative ? 9223372036854775808ULL : 9223372036854775807ULL))
    overflow = true;
#ifndef COMPETITIVE_TRANSPILER_INT_WRAP
  if (overflow) IntOverflow();
#endif
  (void)overflow;
  return static_cast<int64_t>(negative ? 0 - value : value);
}

// Converts a string-like value (Str or Bytes) to an int. The Bytes overload
// lives in bytes.h.
inline Int TextToInt(const Str& x) { return StrToInt(x); }

inline std::string_view SplitTextView(const std::string& text) { return text; }
inline std::string_view SplitTextView(const LineView& view) {
  return view.view();
}

// A fresh split result can be scanned on demand. Own the source and store
// offsets, not pointers: moving the cursor may relocate a short string. The
// element type is separate from the source because a LineView yields owned
// Str or Bytes fields.
template <typename Text, typename Item, typename Source = Text>
class SplitCursor {
 public:
  using Elem = Item;

  explicit SplitCursor(Source source) : source_(std::move(source)) {}
  SplitCursor(Source source, Text sep)
      : source_(std::move(source)), sep_(std::move(sep)) {
    if (sep_->empty()) Fatal("ValueError", "empty separator");
  }

  std::optional<Elem> operator()() {
    const std::string_view text = SplitTextView(source_);
    const size_t n = text.size();
    if (done_) return std::nullopt;
    if (!sep_) {
      while (pos_ < n && IsSpace(text[pos_])) ++pos_;
      if (pos_ == n) return std::nullopt;
    }
    const size_t begin = pos_;
    size_t end = n;
    if (sep_) {
      // The separator itself may contain digits. Delimit first and preserve
      // empty fields, including one after a trailing separator.
      const size_t match = text.find(*sep_, begin);
      if (match == std::string_view::npos) {
        done_ = true;
      } else {
        end = match;
        pos_ = match + sep_->size();
      }
    }
    if constexpr (std::is_same_v<Elem, Int>) {
      if (begin < end) {
        // For whitespace splitting, parse and find the boundary in one pass.
        int64_t value;
        const char* start = text.data() + begin;
        const char* limit = text.data() + end;
        const auto parsed = std::from_chars(start, limit, value);
        if (!sep_) pos_ = static_cast<size_t>(parsed.ptr - text.data());
        if (parsed.ec == std::errc{} &&
            (parsed.ptr == limit || (!sep_ && IsSpace(*parsed.ptr))))
          return Int(value);
      }
    }
    if (!sep_) {
      while (pos_ < n && !IsSpace(text[pos_])) ++pos_;
      end = pos_;
    }
    // Consume the field before the conversion can raise. Preserve the original
    // type for syntax, overflow handling and the error message.
    Text field = end > begin ? Text(text.data() + begin, end - begin) : Text();
    if constexpr (std::is_same_v<Elem, Int>) {
      return TextToInt(field);
    } else {
      return field;
    }
  }

 private:
  Source source_;
  std::optional<Text> sep_;
  size_t pos_ = 0;
  bool done_ = false;
};

template <typename Text>
SplitCursor<Text, Text> SplitView(Text text) {
  return SplitCursor<Text, Text>(std::move(text));
}

template <typename Text>
SplitCursor<Text, Text> SplitView(Text text, Text sep) {
  return SplitCursor<Text, Text>(std::move(text), std::move(sep));
}

template <typename Text>
SplitCursor<Text, Int> SplitInts(Text text) {
  return SplitCursor<Text, Int>(std::move(text));
}

template <typename Text>
SplitCursor<Text, Int> SplitInts(Text text, Text sep) {
  return SplitCursor<Text, Int>(std::move(text), std::move(sep));
}

// Splits a borrowed line view into owned Str or Bytes fields. The cursor owns
// a copy of the source, so the fields remain valid after the source expires.
template <typename Text>
SplitCursor<Text, Text, LineView> SplitView(LineView view) {
  return SplitCursor<Text, Text, LineView>(std::move(view));
}

template <typename Text>
SplitCursor<Text, Text, LineView> SplitView(LineView view, Text sep) {
  return SplitCursor<Text, Text, LineView>(std::move(view), std::move(sep));
}

template <typename Text>
SplitCursor<Text, Int, LineView> SplitInts(LineView view) {
  return SplitCursor<Text, Int, LineView>(std::move(view));
}

template <typename Text>
SplitCursor<Text, Int, LineView> SplitInts(LineView view, Text sep) {
  return SplitCursor<Text, Int, LineView>(std::move(view), std::move(sep));
}

// Materializes the fields of a split cursor as the cursor's owned element type.
template <typename Cursor>
List<typename Cursor::Elem> CollectSplit(Cursor cursor) {
  List<typename Cursor::Elem> result;
  for (;;) {
    auto item = cursor();
    if (!item) break;
    result.vec().push_back(std::move(*item));
  }
  return result;
}

// int(line view): parse a plain decimal with surrounding whitespace in place.
// Anything else is converted to the owning type and parsed by the string
// parser so the full syntax, overflow handling and error message stay shared
// with the owning string/bytes parser.
template <typename Text>
Int ToIntView(const LineView& view) {
  const std::string_view text = view.view();
  size_t begin = 0;
  size_t end = text.size();
  while (begin < end && IsSpace(text[begin])) ++begin;
  while (end > begin && IsSpace(text[end - 1])) --end;
  if (begin < end) {
    int64_t value;
    const auto parsed =
        std::from_chars(text.data() + begin, text.data() + end, value);
    if (parsed.ec == std::errc{} && parsed.ptr == text.data() + end)
      return Int(value);
  }
  const Text original = text.empty() ? Text() : Text(text.data(), text.size());
  return TextToInt(original);
}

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

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline Int IntToInt(const Int& x) { return x; }
#endif

// Generic conversions for templates whose argument type is not known at the
// call site. Known types call the type-specific functions directly.
inline int64_t ToInt(Idx x) { return IntToInt(x); }
inline int64_t ToInt(bool x) { return BoolToInt(x); }
inline int64_t ToInt(const Bool8& x) { return BoolToInt(x); }
inline Int ToInt(double x) { return FloatToInt(x); }
inline Int ToInt(const Str& original) { return StrToInt(original); }
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline Int ToInt(const Int& x) { return IntToInt(x); }
#endif

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_TO_INT_H_
