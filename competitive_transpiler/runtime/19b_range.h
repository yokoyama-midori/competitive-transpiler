// ---------------------------------------------------------------------------
// Lazy range values: a range keeps its bounds and does not allocate elements.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_19B_RANGE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_19B_RANGE_H_
#include "09b_length.h"
#include "15_builtins.h"
#include "19_iterators.h"

namespace pyrt {

struct Range {
  Int start;
  Int stop;
  Int step;
  int64_t n;
};

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline int64_t RangeCount(const Int& start, const Int& stop, const Int& step) {
  const Int n = RangeLen(start, stop, step);
  if (!n.fits_i64()) Fatal("OverflowError", "range is too long");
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

inline Int Len(const Range& r) { return Int(r.n); }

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

inline Int At(const Range& r, const Int& index) {
  Int i = index;
  if (i < Int(0)) i += Int(r.n);
  if (i < Int(0) || i >= Int(r.n))
    Fatal("IndexError", "range object index out of range");
  return r.start + i * r.step;
}

inline Range SliceRangeValue(const Range& r, const std::optional<Int>& lower,
                             const std::optional<Int>& upper,
                             const std::optional<Int>& step) {
  const RangeSlice s = SliceRange(r.start, r.stop, r.step, lower, upper, step);
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
  const Int count = s.length;
  if (!count.fits_i64()) Fatal("OverflowError", "range is too long");
  const int64_t n = IdxOf(count);
#else
  const Int count = s.length;
  const int64_t n = count;
#endif
  return Range{s.first, s.stop, s.step, n};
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

inline Iter<Int> RangeIter(const Range& r) {
  auto state = std::make_shared<std::pair<Int, Int>>(r.start, Int(r.n));
  const Int step = r.step;
  return Iter<Int>::FromPull([state, step]() -> std::optional<Int> {
    if (state->second == Int(0)) return std::nullopt;
    const Int value = state->first;
    state->first += step;
    state->second -= Int(1);
    return value;
  });
}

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

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_19B_RANGE_H_
