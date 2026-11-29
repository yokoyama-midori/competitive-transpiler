// ---------------------------------------------------------------------------
// Miscellaneous
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_37_MISC_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_37_MISC_H_
#include "00_prelude.h"
#include "32_exceptions.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

inline void Assert(bool condition, const Str& message, bool has_message) {
  if (condition) return;
  std::fflush(stdout);
  if (has_message) {
    std::fprintf(stderr, "AssertionError: %s\n", message.c_str());
  } else {
    std::fprintf(stderr, "AssertionError\n");
  }
  std::_Exit(1);  // skip destructors: freeing a long chain of objects would
                  // recurse deeply
}

// a, *b, c = list
template <typename T>
void CheckUnpackStar(const List<T>& list, Idx at_least) {
  if (list.size() >= at_least) return;
  Fatal("ValueError", "not enough values to unpack (expected at least " +
                          std::to_string(at_least) + ", got " +
                          std::to_string(list.size()) + ")");
}

// The starred part of `a, *b, c = list`: a new list without the first
// `before` and the last `after` elements.
template <typename T>
List<T> StarRest(const List<T>& list, Idx before, Idx after) {
  List<T> result;
  auto& v = list.vec();
  result.vec().assign(v.begin() + before, v.end() - after);
  return result;
}

inline void CheckStarArgumentCount(size_t count, size_t required, bool exact) {
  if (count < required)
    Fatal("TypeError", "missing required positional arguments");
  if (exact && count > required)
    Fatal("TypeError", "too many positional arguments");
}

inline int64_t BitLength(Idx x) {
  uint64_t u = x < 0 ? 0 - static_cast<uint64_t>(x) : static_cast<uint64_t>(x);
  return u == 0 ? 0 : 64 - __builtin_clzll(u);
}

inline int64_t BitCount(Idx x) {
  uint64_t u = x < 0 ? 0 - static_cast<uint64_t>(x) : static_cast<uint64_t>(x);
  return __builtin_popcountll(u);
}

template <typename T>
void CheckUnpack(const List<T>& list, Idx expected) {
  if (list.size() == expected) return;
  if (list.size() > expected) {
    Fatal("ValueError", "too many values to unpack (expected " +
                            std::to_string(expected) + ")");
  }
  Fatal("ValueError", "not enough values to unpack (expected " +
                          std::to_string(expected) + ", got " +
                          std::to_string(list.size()) + ")");
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline int64_t BitLength(const Int& x) {
  return static_cast<int64_t>(x.bit_length());
}
inline int64_t BitCount(const Int& x) {
  return static_cast<int64_t>(x.bit_count());
}
#endif

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_37_MISC_H_
