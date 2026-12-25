// ---------------------------------------------------------------------------
// Lazy range values: a range keeps its bounds and does not allocate elements.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_RANGE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_RANGE_H_
#include "length.h"
#include "iterators.h"

namespace rt {

inline int64_t RangeNext(int64_t i, int64_t stop, int64_t step) {
  int64_t next;
  return __builtin_add_overflow(i, step, &next) ? stop : next;
}

// len(range(start, stop, step)):
// Compute the count without materializing elements (128-bit to avoid overflow).
inline int64_t RangeLen(int64_t start, int64_t stop, int64_t step) {
  if (step == 0) Fatal("ValueError", "range() arg 3 must not be zero");
  const __int128 s = start, e = stop, d = step;
  if (d > 0) return e > s ? static_cast<int64_t>((e - s + d - 1) / d) : 0;
  return s > e ? static_cast<int64_t>((s - e + (-d) - 1) / (-d)) : 0;
}

inline bool RangeContinues(int64_t i, int64_t stop, int64_t step) {
  return step > 0 ? i < stop : i > stop;
}

inline void CheckRangeStep(int64_t step) {
  if (step == 0) Fatal("ValueError", "range() arg 3 must not be zero");
}

// A sliced range can be iterated without materializing either range or slice.
#ifndef COMPETITIVE_TRANSPILER_INT_PROMOTE
struct RangeSlice {
  __int128 first;
  __int128 stop;
  __int128 step;
  __int128 length;
};

inline RangeSlice SliceRange(int64_t start, int64_t stop, int64_t step,
                             std::optional<int64_t> lower,
                             std::optional<int64_t> upper,
                             std::optional<int64_t> slice_step) {
  const __int128 stride = slice_step.value_or(1);
  if (stride == 0) Fatal("ValueError", "slice step cannot be zero");
  const __int128 a = start, b = stop, d = step;
  const __int128 length = d > 0 ? (a < b ? 1 + (b - a - 1) / d : 0)
                                : (a > b ? 1 + (a - b - 1) / -d : 0);
  const bool reverse = stride < 0;
  const __int128 low = reverse ? -1 : 0;
  const __int128 high = reverse ? length - 1 : length;
  const auto endpoint = [&](std::optional<int64_t> value, __int128 fallback) {
    if (!value) return fallback;
    __int128 index = *value;
    if (index < 0) index += length;
    return std::min(high, std::max(low, index));
  };
  const __int128 first = endpoint(lower, reverse ? high : low);
  const __int128 last = endpoint(upper, reverse ? low : high);
  const __int128 distance = reverse ? first - last : last - first;
  const __int128 count =
      distance <= 0 ? 0 : 1 + (distance - 1) / (reverse ? -stride : stride);
  return {count == 0 ? 0 : a + first * d, a + last * d, d * stride, count};
}
#else
inline Int RangeLen(const Int& start, const Int& stop, const Int& step);

struct RangeSlice {
  Int first;
  Int stop;
  Int step;
  Int length;
};

inline RangeSlice SliceRange(const Int& start, const Int& stop, const Int& step,
                             const std::optional<Int>& lower,
                             const std::optional<Int>& upper,
                             const std::optional<Int>& slice_step) {
  const Int zero(0), one(1), minus_one(-1);
  const Int stride = slice_step.value_or(one);
  if (stride == zero) Fatal("ValueError", "slice step cannot be zero");
  const Int length = RangeLen(start, stop, step);
  const bool reverse = stride < zero;
  const Int low = reverse ? minus_one : zero;
  const Int high = reverse ? length - one : length;
  const auto endpoint = [&](const std::optional<Int>& value,
                            const Int& fallback) {
    if (!value) return fallback;
    Int index = *value;
    if (index < zero) index += length;
    return std::min(high, std::max(low, index));
  };
  const Int first = endpoint(lower, reverse ? high : low);
  const Int last = endpoint(upper, reverse ? low : high);
  const Int distance = reverse ? first - last : last - first;
  const Int count = distance <= zero
                        ? zero
                        : one + (distance - one) / (reverse ? -stride : stride);
  return {count == zero ? zero : start + first * step, start + last * step,
          step * stride, count};
}
#endif

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline Int RangeLen(const Int& start, const Int& stop, const Int& step) {
  if (step.IsZero()) Fatal("ValueError", "range() arg 3 must not be zero");
  if (step.Sign() > 0)
    return stop > start ? (stop - start + step - Int(1)) / step : Int();
  return start > stop ? (start - stop + (-step) - Int(1)) / (-step) : Int();
}
#endif

struct Range {
  Int start;
  Int stop;
  Int step;
  int64_t n;
};

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline int64_t RangeCount(const Int& start, const Int& stop, const Int& step) {
  const Int n = RangeLen(start, stop, step);
  if (!n.FitsI64()) Fatal("OverflowError", "range is too long");
  return IdxOf(n);
}
#else
inline int64_t RangeCount(int64_t start, int64_t stop, int64_t step) {
  if (step == 0) Fatal("ValueError", "range() arg 3 must not be zero");
  const __int128 distance = step > 0 ? static_cast<__int128>(stop) - start
                                     : static_cast<__int128>(start) - stop;
  const __int128 stride =
      step > 0 ? static_cast<__int128>(step) : -static_cast<__int128>(step);
  const __int128 count = distance > 0 ? 1 + (distance - 1) / stride : 0;
  if (count > static_cast<__int128>(INT64_MAX))
    Fatal("OverflowError", "range is too long");
  return static_cast<int64_t>(count);
}
#endif

inline Range MakeRange(const Int& start, const Int& stop, const Int& step) {
  return Range{start, stop, step, RangeCount(start, stop, step)};
}

// The range builtin used as a value (callable with 1 to 3 arguments).
struct RangeFunc {
  Range operator()(const Int& stop) const {
    return MakeRange(Int(0), stop, Int(1));
  }
  Range operator()(const Int& start, const Int& stop) const {
    return MakeRange(start, stop, Int(1));
  }
  Range operator()(const Int& start, const Int& stop, const Int& step) const {
    return MakeRange(start, stop, step);
  }
  bool operator==(const RangeFunc&) const { return true; }
  bool operator!=(const RangeFunc&) const { return false; }
};

inline bool Truth(const RangeFunc&) { return true; }

inline Int RangeLen(const Range& r) { return Int(r.n); }

inline bool Truth(const Range& r) { return r.n != 0; }

inline List<Int> RangeToList(const Range& r) {
  List<Int> result;
  result.vec().reserve(static_cast<size_t>(r.n));
  Int value = r.start;
  for (int64_t i = 0; i < r.n; i++) {
    result.vec().push_back(value);
    value += r.step;
  }
  return result;
}

inline List<Int> AsList(const Range& r) { return RangeToList(r); }

inline List<Int> Reversed(const Range& r) {
  List<Int> result;
  result.vec().reserve(static_cast<size_t>(r.n));
  Int value = r.start + Int(r.n - 1) * r.step;
  for (int64_t i = 0; i < r.n; i++) {
    result.vec().push_back(value);
    value -= r.step;
  }
  return result;
}

inline Int RangeAt(const Range& r, const Int& index) {
  Int i = index;
  if (i < Int(0)) i += Int(r.n);
  if (i < Int(0) || i >= Int(r.n))
    Fatal("IndexError", "range object index out of range");
  return r.start + i * r.step;
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline Range RangeFromSlice(const RangeSlice& s) {
  const Int count = s.length;
  if (!count.FitsI64()) Fatal("OverflowError", "range is too long");
  return Range{s.first, s.stop, s.step, IdxOf(count)};
}
#else
#ifdef COMPETITIVE_TRANSPILER_INT_WRAP
inline Range RangeFromSlice(const RangeSlice& s) {
  return Range{static_cast<Int>(s.first), static_cast<Int>(s.stop),
               static_cast<Int>(s.step), static_cast<int64_t>(s.length)};
}
#else
inline Range RangeFromSlice(const RangeSlice& s) {
  // Slicing cannot increase r.n, but the exclusive stop and stride can grow.
  const auto narrow = [](__int128 value) -> Int {
    if (value < INT64_MIN || value > INT64_MAX) IntOverflow();
    return static_cast<Int>(value);
  };
  return Range{narrow(s.first), narrow(s.stop), narrow(s.step),
               static_cast<int64_t>(s.length)};
}
#endif
#endif

inline Range SliceRangeValue(const Range& r, const std::optional<Int>& lower,
                             const std::optional<Int>& upper,
                             const std::optional<Int>& step) {
  return RangeFromSlice(
      SliceRange(r.start, r.stop, r.step, lower, upper, step));
}

inline bool RangeContains(const Range& r, const Int& x) {
  if (r.step > Int(0)) {
    if (x < r.start || x >= r.stop) return false;
  } else {
    if (x > r.start || x <= r.stop) return false;
  }
  return (x - r.start) % r.step == Int(0);
}

inline Int RangeIndex(const Range& r, const Int& x) {
  if (!RangeContains(r, x)) Fatal("ValueError", "x is not in range");
  return (x - r.start) / r.step;
}

inline Int RangeCountValue(const Range& r, const Int& x) {
  return Int(RangeContains(r, x) ? 1 : 0);
}

inline bool RangeEqual(const Range& a, const Range& b) {
  if (a.n != b.n) return false;
  if (a.n == 0) return true;
  return a.start == b.start && (a.n == 1 || a.step == b.step);
}

inline Str Repr(const Range& r) {
  Str out = "range(";
  out += ToStr(r.start);
  out += ", ";
  out += ToStr(r.stop);
  if (r.step != Int(1)) {
    out += ", ";
    out += ToStr(r.step);
  }
  out += ")";
  return out;
}

inline Str ToStr(const Range& r) { return Repr(r); }

// A concrete cursor over a range: yields each value without materializing the
// range.
class RangeCursor {
 public:
  using Elem = Int;
  using Slot = typename Iter<Int>::Slot;

  explicit RangeCursor(const Range& r)
      : value_(r.start), step_(r.step), remaining_(r.n) {}

  std::optional<Slot> operator()() {
    if (remaining_ == 0) return std::nullopt;
    const Int value = value_;
    --remaining_;
    if (remaining_ > 0) value_ += step_;
    return static_cast<Slot>(value);
  }

 private:
  Int value_;
  Int step_;
  int64_t remaining_;
};

inline Iter<Int> RangeIter(const Range& r) { return BoxCursor(RangeCursor(r)); }

inline Iter<Int> RangeReversed(const Range& r) {
  auto state = std::make_shared<std::pair<Int, Int>>(
      r.start + Int(r.n - 1) * r.step, Int(r.n));
  const Int step = -r.step;
  return Iter<Int>::FromPull([state, step]() -> std::optional<Int> {
    if (state->second == Int(0)) return std::nullopt;
    const Int value = state->first;
    state->first += step;
    state->second -= Int(1);
    return value;
  });
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_RANGE_H_
