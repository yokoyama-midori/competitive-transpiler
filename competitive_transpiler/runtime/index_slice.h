// ---------------------------------------------------------------------------
// Indexing and slicing

// The index of an element of a sequence of n elements: i for 0 <= i < n, i + n
// for -n <= i < 0 (counted from the end), IndexError otherwise. The common case
// (0 <= i < n) takes one comparison: as an unsigned number, a negative i is
// huge. The rest is on a slow path, and the error is raised by a function that
// is not inlined (it builds a std::string). With
// COMPETITIVE_TRANSPILER_NO_BOUNDS (competitive_transpiler without
// --bounds-check) the range is not checked; a negative i is still counted from
// the end.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_INDEX_SLICE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_INDEX_SLICE_H_
#include "prelude.h"
#include "int_arith.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

[[noreturn]] __attribute__((noinline, cold)) inline void IndexFail(
    const char* message) {
  Fatal("IndexError", message);
}

inline int64_t NormalizeIndex(int64_t i, int64_t n, const char* message) {
#ifdef COMPETITIVE_TRANSPILER_NO_BOUNDS
  (void)message;
  return i < 0 ? i + n : i;
#else
  // Negative indices are common in stack-like list code.
  if (i < 0) i += n;
  if (__builtin_expect(static_cast<uint64_t>(i) >= static_cast<uint64_t>(n), 0))
    IndexFail(message);
  return i;
#endif
}

// list[i]. Usable as an lvalue.
// (The vector and its size are read once: reading them through the shared_ptr
// twice costs more instructions in a hot loop.)
template <typename T>
typename List<T>::Slot& ListAt(const List<T>& list, Idx i) {
  auto& v = list.vec();
  return v[static_cast<size_t>(NormalizeIndex(i, static_cast<int64_t>(v.size()),
                                              "list index out of range"))];
}

// list[i] = value (only the error message differs for assignment)
template <typename T>
typename List<T>::Slot& ListAtStore(const List<T>& list, Idx i) {
  auto& v = list.vec();
  return v[static_cast<size_t>(
      NormalizeIndex(i, static_cast<int64_t>(v.size()),
                     "list assignment index out of range"))];
}

// str[i]
inline Str StrAt(const Str& s, Idx i) {
  const int64_t n = static_cast<int64_t>(s.size());
  return Str(1, s[static_cast<size_t>(
                    NormalizeIndex(i, n, "string index out of range"))]);
}

// dict[key]
template <typename K, typename V>
V& DictAt(const Dict<K, V>& dict, const typename Identity<K>::Type& key) {
  auto* entry = dict.Find(key);
  if (entry != nullptr) return entry->second;
  if (dict.Mode() == 1) return dict.Upsert(key, dict.Default());
  if (dict.Mode() == 2) {
    static V zero;
    zero = V();
    return zero;
  }
  RaiseKeyError(key);
}

#ifndef COMPETITIVE_TRANSPILER_INT_PROMOTE
// dict[float] against an integer-keyed dict: Python matches an integral float
// to the equal integer key, and treats a non-integral one as a different key.
template <typename K, typename V,
          typename = std::enable_if_t<std::is_integral_v<K>>>
V& DictAt(const Dict<K, V>& dict, double key) {
  const double lo = static_cast<double>(std::numeric_limits<K>::lowest());
  const double hi = static_cast<double>(std::numeric_limits<K>::max());
  if (std::isfinite(key) && std::floor(key) == key && key >= lo && key <= hi) {
    return DictAt(dict, static_cast<K>(key));
  }
  if (dict.Mode() == 2) {
    static V zero;
    zero = V();
    return zero;
  }
  if (dict.Mode() == 1) {
    // A defaultdict would insert a float key; an integer-keyed dict cannot.
    Fatal("TypeError", "float key for an integer-keyed defaultdict");
  }
  RaiseKeyError(key);
}
#endif

#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
// dict[complex] against a plain numeric-keyed dict: only a complex with a
// zero imaginary part can match, through its real part (1+0j matches 1).
template <typename K, typename V,
          typename = std::enable_if_t<IsInt<K> || std::is_floating_point_v<K>>>
V& DictAt(const Dict<K, V>& dict, Complex key) {
  K converted;
  if (ComplexKey(key, converted)) return DictAt(dict, converted);
  if (dict.Mode() == 2) {
    static V zero;
    zero = V();
    return zero;
  }
  if (dict.Mode() == 1) {
    // A defaultdict would insert a complex key; a plain numeric-keyed dict
    // cannot hold every complex key.
    Fatal("TypeError", std::is_floating_point_v<K>
                           ? "complex key for a float-keyed defaultdict"
                           : "complex key for an integer-keyed defaultdict");
  }
  RaiseKeyError(key);
}
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS

struct SliceBounds {
  int64_t start;
  int64_t step;
  int64_t length;
  int64_t stop;
};

// Normalize both endpoints into the interval allowed by the direction of
// travel.
inline SliceBounds SliceIndices(int64_t n, std::optional<int64_t> lo,
                                std::optional<int64_t> hi,
                                std::optional<int64_t> step_arg) {
  const int64_t step = step_arg.value_or(1);
  if (step == 0) Fatal("ValueError", "slice step cannot be zero");
  const bool reverse = step < 0;
  const int64_t low = reverse ? -1 : 0;
  const int64_t high = n + low;
  const auto endpoint = [&](std::optional<int64_t> bound, int64_t fallback) {
    if (!bound) return fallback;
    const int64_t index = *bound;
    return std::clamp(index < 0 ? n + index : index, low, high);
  };
  const int64_t start = endpoint(lo, reverse ? high : low);
  const int64_t stop = endpoint(hi, reverse ? low : high);
  const int64_t distance = reverse ? start - stop : stop - start;
  // Unsigned magnitude also represents the stride INT64_MIN.
  const uint64_t stride = reverse ? uint64_t{0} - static_cast<uint64_t>(step)
                                  : static_cast<uint64_t>(step);
  const int64_t length =
      distance <= 0 ? 0
                    : 1 + static_cast<int64_t>(
                              static_cast<uint64_t>(distance - 1) / stride);
  return {start, step, length, stop};
}

template <typename T>
List<T> ListSlice(const List<T>& list, std::optional<int64_t> lo,
                  std::optional<int64_t> hi, std::optional<int64_t> step) {
  const SliceBounds b = SliceIndices(list.size(), lo, hi, step);
  List<T> result;
  result.vec().reserve(static_cast<size_t>(b.length));
  int64_t i = b.start;
  for (int64_t k = 0; k < b.length; ++k, i += b.step) {
    result.vec().push_back(list.vec()[static_cast<size_t>(i)]);
  }
  return result;
}

inline Str StrSlice(const Str& s, std::optional<int64_t> lo,
                    std::optional<int64_t> hi, std::optional<int64_t> step) {
  const SliceBounds b =
      SliceIndices(static_cast<int64_t>(s.size()), lo, hi, step);
  Str result;
  int64_t i = b.start;
  for (int64_t k = 0; k < b.length; ++k, i += b.step) {
    result += s[static_cast<size_t>(i)];
  }
  return result;
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
// --bigint: when indices and slice ends are Int
template <typename T>
List<T> ListSlice(const List<T>& list, const std::optional<Int>& lo,
                  const std::optional<Int>& hi,
                  const std::optional<Int>& step) {
  return ListSlice(list, BoundOf(lo), BoundOf(hi), BoundOf(step));
}
inline Str StrSlice(const Str& s, const std::optional<Int>& lo,
                    const std::optional<Int>& hi,
                    const std::optional<Int>& step) {
  return StrSlice(s, BoundOf(lo), BoundOf(hi), BoundOf(step));
}
#endif

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
// Look up a dict with integer (big) keys using a float
template <typename K, typename V,
          typename = std::enable_if_t<std::is_same_v<K, Int>>>
V& DictAt(const Dict<K, V>& dict, double key) {
  if (std::isfinite(key) && std::floor(key) == key &&
      key >= static_cast<double>(std::numeric_limits<int64_t>::min()) &&
      key <= static_cast<double>(std::numeric_limits<int64_t>::max())) {
    return DictAt(dict, Int(static_cast<int64_t>(key)));
  }
  if (dict.Mode() == 2) {
    static V zero;
    zero = V();
    return zero;
  }
  if (dict.Mode() == 1) {
    Fatal("TypeError", "float key for an integer-keyed defaultdict");
  }
  RaiseKeyError(key);
}

// Python treats 1 and 1.0 as the same dictionary key.
template <typename K, typename V,
          typename = std::enable_if_t<std::is_floating_point_v<K>>>
V& DictAt(const Dict<K, V>& dict, const Int& key) {
  return DictAt(dict, static_cast<K>(key));
}

// Look up a complex-keyed dict with an integer
#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
template <typename V, typename Probe,
          typename = std::enable_if_t<std::is_same_v<std::decay_t<Probe>, Int>>>
V& DictAt(const Dict<Complex, V>& dict, const Probe& key) {
  Complex converted;
  if (ComplexKey(key, converted)) return DictAt(dict, converted);
  if (dict.Mode() == 2) {
    static V zero;
    zero = V();
    return zero;
  }
  if (dict.Mode() == 1) {
    Fatal("TypeError", "int key for a complex-keyed defaultdict");
  }
  RaiseKeyError(key);
}
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
#endif

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_INDEX_SLICE_H_
