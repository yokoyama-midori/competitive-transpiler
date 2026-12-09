// ---------------------------------------------------------------------------
// Seeded random operations preserve Python's sequence of draws.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_27_RANDOM_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_27_RANDOM_H_
#include <array>
#include <numeric>
#include <unordered_set>
#include "00_prelude.h"
#include "19b_range.h"
#include "37_misc.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

inline int64_t BitLength(Idx x);

// Supply the MT19937 initial state for Python's integer seed convention.
// The standard engine then owns the recurrence and output tempering.
struct PythonMtSeed {
  using result_type = uint32_t;
  const uint32_t* words;
  size_t count;

  template <typename It>
  void generate(It first, It last) {
    constexpr size_t size = std::mt19937::state_size;
    std::array<uint32_t, size> state;
    state[0] = 19650218U;
    const auto fold = [](uint32_t word) { return word ^ (word >> 30); };
    for (size_t i = 1; i < size; ++i) {
      state[i] = 1812433253U * fold(state[i - 1]) + static_cast<uint32_t>(i);
    }

    uint32_t previous = state.front();
    const size_t keyed_steps = std::max(size, count);
    // Visit slots 1 through 623 cyclically; each visit uses the last word
    // written.
    for (size_t step = 0; step < keyed_steps + size - 1; ++step) {
      const size_t slot = 1 + step % (size - 1);
      const uint32_t mixed = fold(previous);
      if (step < keyed_steps) {
        const size_t key = step % count;
        previous = (state[slot] ^ (mixed * 1664525U)) + words[key] +
                   static_cast<uint32_t>(key);
      } else {
        previous =
            (state[slot] ^ (mixed * 1566083941U)) - static_cast<uint32_t>(slot);
      }
      state[slot] = previous;
    }
    state[0] = uint32_t{1} << 31;
    std::copy_n(state.begin(), last - first, first);
  }
};

struct MersenneTwister {
  std::optional<std::mt19937> engine;

  void Load(const uint32_t* words, size_t count) {
    PythonMtSeed seed{words, count};
    engine.emplace(seed);
  }

  uint32_t Next() {
    if (!engine) {
      std::random_device device;
      const uint32_t words[] = {device(), device(), device(), device()};
      Load(words, 4);
    }
    return static_cast<uint32_t>((*engine)());
  }
};

inline MersenneTwister& Generator() {
  static MersenneTwister generator;
  return generator;
}

inline void Seed() { Generator().engine.reset(); }

inline void Seed(Idx value) {
  const uint64_t magnitude = value < 0
                                 ? uint64_t{0} - static_cast<uint64_t>(value)
                                 : static_cast<uint64_t>(value);
  const uint32_t words[] = {static_cast<uint32_t>(magnitude),
                            static_cast<uint32_t>(magnitude >> 32)};
  Generator().Load(words, words[1] == 0 ? 1 : 2);
}

inline double RandomFloat() {
  uint32_t a = Generator().Next() >> 5, b = Generator().Next() >> 6;
  return (a * 67108864.0 + b) * (1.0 / 9007199254740992.0);
}

inline int64_t GetRandBits(Idx k) {
  if (k < 0) Fatal("ValueError", "number of bits must be non-negative");
  if (k > 63)
    Fatal("OverflowError", "getrandbits: more than 63 bits are not supported");
  if (k == 0) return 0;
  if (k <= 32) return static_cast<int64_t>(Generator().Next() >> (32 - k));
  uint64_t low = Generator().Next();
  uint64_t high = Generator().Next() >> (64 - k);
  return static_cast<int64_t>(low | (high << 32));
}

// A random integer in [0, n) (n > 0), by rejection like CPython's _randbelow.
inline int64_t RandBelow(Idx n) {
  int64_t k = BitLength(n);
  int64_t r = GetRandBits(k);
  while (r >= n) r = GetRandBits(k);
  return r;
}

inline int64_t RandRange(Idx stop) {
  if (stop <= 0) Fatal("ValueError", "empty range for randrange()");
  return RandBelow(stop);
}

inline __int128 RandRangeOffset(__int128 count) {
  if (count <= INT64_MAX) return RandBelow(static_cast<int64_t>(count));
  // A range over signed 64-bit endpoints can contain up to 2^64 positions.
  // Consume low words first, including the extra rejection bit at 2^64.
  for (;;) {
    const uint64_t low = Generator().Next();
    const uint64_t high = Generator().Next();
    const __int128 offset = low | (high << 32);
    if (count > UINT64_MAX && (Generator().Next() >> 31) != 0) continue;
    if (offset < count) return offset;
  }
}

inline int64_t RandRangeAt(Idx start, __int128 count, Idx step) {
  return static_cast<int64_t>(static_cast<__int128>(start) +
                              step * RandRangeOffset(count));
}

inline int64_t RandRange(Idx start, Idx stop, Idx step) {
  if (step == 0) Fatal("ValueError", "zero step for randrange()");
  const __int128 distance = step > 0 ? static_cast<__int128>(stop) - start
                                     : static_cast<__int128>(start) - stop;
  if (distance <= 0) {
    std::string range = std::to_string(start) + ", " + std::to_string(stop);
    if (step != 1) range += ", " + std::to_string(step);
    Fatal("ValueError", "empty range in randrange(" + range + ")");
  }
  const __int128 increment = static_cast<int64_t>(step);
  const __int128 stride = increment < 0 ? -increment : increment;
  return RandRangeAt(start, 1 + (distance - 1) / stride, step);
}

inline int64_t RandRange(Idx start, Idx stop) {
  return RandRange(start, stop, 1);
}

inline int64_t RandInt(Idx a, Idx b) {
  const __int128 count = static_cast<__int128>(b) - a + 1;
  if (count <= 0) return RandRange(a, b + 1);
  return RandRangeAt(a, count, 1);
}

inline double Uniform(double a, double b) {
  return a + (b - a) * RandomFloat();
}

template <typename T>
void Shuffle(List<T>& list) {
  auto& v = list.vec();
  for (int64_t i = static_cast<int64_t>(v.size()) - 1; i >= 1; i--) {
    int64_t j = RandBelow(i + 1);
    std::swap(v[i], v[j]);
  }
}

template <typename T>
T Choice(const List<T>& list) {
  if (list.vec().empty())
    Fatal("IndexError", "Cannot choose from an empty sequence");
  return T(list.vec()[RandBelow(static_cast<int64_t>(list.vec().size()))]);
}

inline Str Choice(const Str& s) {
  if (s.empty()) Fatal("IndexError", "Cannot choose from an empty sequence");
  return Str(1, s[RandBelow(static_cast<int64_t>(s.size()))]);
}

inline Int Choice(const Range& r) {
  if (r.n == 0) Fatal("IndexError", "Cannot choose from an empty sequence");
  return r.start + Int(RandBelow(r.n)) * r.step;
}

// Pick positions, so repeated values are still distinct population entries.
template <typename T>
List<T> Sample(const List<T>& population, Idx k) {
  const auto& values = population.vec();
  const int64_t n = static_cast<int64_t>(values.size());
  if (k < 0 || k > n)
    Fatal("ValueError", "Sample larger than population or is negative");
  List<T> result;
  auto& out = result.vec();
  if (k == 0) return result;
  out.reserve(static_cast<size_t>(k));

  // Preserve the strategy cutover, since each strategy consumes different
  // draws.
  unsigned __int128 dense_limit = 21;
  if (k > 5) {
    const auto target = static_cast<unsigned __int128>(k) * 3;
    unsigned __int128 power = 1;
    while (power < target) power *= 4;
    dense_limit += power;
  }
  if (static_cast<unsigned __int128>(n) <= dense_limit) {
    std::vector<size_t> positions(values.size());
    std::iota(positions.begin(), positions.end(), size_t{0});
    while (out.size() < static_cast<size_t>(k)) {
      const auto slot = static_cast<size_t>(
          RandBelow(static_cast<int64_t>(positions.size())));
      const size_t selected = positions[slot];
      positions[slot] = positions.back();
      positions.pop_back();
      out.push_back(values[selected]);
    }
  } else {
    std::unordered_set<size_t> used;
    while (out.size() < static_cast<size_t>(k)) {
      const auto selected = static_cast<size_t>(RandBelow(n));
      if (used.insert(selected).second) out.push_back(values[selected]);
    }
  }
  return result;
}

inline List<Int> Sample(const Range& r, Idx k) {
  const int64_t n = r.n;
  if (k < 0 || k > n)
    Fatal("ValueError", "Sample larger than population or is negative");
  List<Int> result;
  auto& out = result.vec();
  if (k == 0) return result;
  out.reserve(static_cast<size_t>(k));

  unsigned __int128 dense_limit = 21;
  if (k > 5) {
    const auto target = static_cast<unsigned __int128>(k) * 3;
    unsigned __int128 power = 1;
    while (power < target) power *= 4;
    dense_limit += power;
  }
  if (static_cast<unsigned __int128>(n) <= dense_limit) {
    std::vector<size_t> positions(static_cast<size_t>(n));
    std::iota(positions.begin(), positions.end(), size_t{0});
    while (out.size() < static_cast<size_t>(k)) {
      const auto slot = static_cast<size_t>(
          RandBelow(static_cast<int64_t>(positions.size())));
      const size_t selected = positions[slot];
      positions[slot] = positions.back();
      positions.pop_back();
      out.push_back(r.start + Int(static_cast<int64_t>(selected)) * r.step);
    }
  } else {
    std::unordered_set<size_t> used;
    while (out.size() < static_cast<size_t>(k)) {
      const auto selected = static_cast<size_t>(RandBelow(n));
      if (used.insert(selected).second)
        out.push_back(r.start + Int(static_cast<int64_t>(selected)) * r.step);
    }
  }
  return result;
}

// random.choices(population, k=k) without weights.
template <typename T>
List<T> Choices(const List<T>& population, Idx k) {
  List<T> result;
  int64_t n = static_cast<int64_t>(population.vec().size());
  for (int64_t i = 0; i < k; i++) {
    if (n == 0) Fatal("IndexError", "list index out of range");
    result.vec().push_back(
        population.vec()[static_cast<int64_t>(std::floor(RandomFloat() * n))]);
  }
  return result;
}

inline List<Int> Choices(const Range& r, Idx k) {
  List<Int> result;
  for (int64_t i = 0; i < k; i++) {
    if (r.n == 0) Fatal("IndexError", "list index out of range");
    result.vec().push_back(
        r.start +
        Int(static_cast<int64_t>(std::floor(RandomFloat() * r.n))) * r.step);
  }
  return result;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_27_RANDOM_H_
