// ---------------------------------------------------------------------------
// slice object: slice(stop), slice(start, stop[,
// step]). start, stop, and step are int or None.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_46_SLICE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_46_SLICE_H_
#include "00_prelude.h"
#include "08_index_slice.h"
#include "32_exceptions.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

struct SliceObj {
  std::optional<int64_t> start, stop, step;
  bool operator==(const SliceObj& o) const {
    return start == o.start && stop == o.stop && step == o.step;
  }
  bool operator!=(const SliceObj& o) const { return !(*this == o); }
};

inline SliceObj MakeSlice(std::optional<int64_t> stop) {
  return SliceObj{std::nullopt, stop, std::nullopt};
}
inline SliceObj MakeSlice(std::optional<int64_t> start,
                          std::optional<int64_t> stop,
                          std::optional<int64_t> step = std::nullopt) {
  return SliceObj{start, stop, step};
}

inline Str SliceField(const std::optional<int64_t>& v) {
  return v ? std::to_string(*v) : Str("None");
}
inline Str Repr(const SliceObj& s) {
  return "slice(" + SliceField(s.start) + ", " + SliceField(s.stop) + ", " +
         SliceField(s.step) + ")";
}
inline Str ToStr(const SliceObj& s) { return Repr(s); }

// slice.indices(length): (start, stop, step)
inline std::tuple<int64_t, int64_t, int64_t> SliceIndicesOf(const SliceObj& s,
                                                            int64_t length) {
  if (length < 0) Fatal("ValueError", "length should not be negative");
  const SliceBounds b = SliceIndices(length, s.start, s.stop, s.step);
  return {b.start, b.stop, b.step};
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline std::tuple<Int, Int, Int> SliceIndicesOf(const SliceObj& s,
                                                const Int& length) {
  auto [a, b, c] = SliceIndicesOf(s, IdxOf(length));
  return {Int(a), Int(b), Int(c)};
}
#endif

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_46_SLICE_H_
