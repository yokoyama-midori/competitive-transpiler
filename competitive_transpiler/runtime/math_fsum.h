// math.fsum (exact summation)
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_MATH_FSUM_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_MATH_FSUM_H_
#include <array>
#include <cstring>
#include "prelude.h"
#include "exceptions.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

// Each finite binary64 value is an integer multiple of 2^-1074. Accumulate
// those units exactly, then retain 53 bits with a guard and sticky bit.
class FsumUnits {
 public:
  void Reset() { words_ = {}; }

  void Add(double value) {
    uint64_t bits;
    static_assert(
        sizeof(bits) == sizeof(value) && std::numeric_limits<double>::is_iec559,
        "fsum requires binary64");
    std::memcpy(&bits, &value, sizeof(bits));
    const unsigned exponent = (bits >> 52) & 0x7ff;
    const uint64_t fraction = bits & ((uint64_t{1} << 52) - 1);
    const uint64_t significand = fraction | (exponent ? uint64_t{1} << 52 : 0);
    const unsigned shift = exponent ? exponent - 1 : 0;
    const unsigned index = shift / 64;
    const unsigned offset = shift % 64;
    const bool negative = bits >> 63;
    Apply(index, significand << offset, negative);
    if (offset != 0) Apply(index + 1, significand >> (64 - offset), negative);
  }

  double Rounded() const {
    const bool negative = words_.back() >> 63;
    Words magnitude = words_;
    if (negative) {
      uint64_t carry = 1;
      for (uint64_t& word : magnitude) {
        word = ~word + carry;
        carry = carry && word == 0;
      }
    }
    size_t end = magnitude.size();
    while (end != 0 && magnitude[end - 1] == 0) --end;
    if (end == 0) return 0.0;
    const unsigned length = static_cast<unsigned>((end - 1) * 64) + 64 -
                            __builtin_clzll(magnitude[end - 1]);
    const unsigned dropped = length > 53 ? length - 53 : 0;
    const unsigned index = dropped / 64;
    const unsigned offset = dropped % 64;
    uint64_t rounded = magnitude[index] >> offset;
    if (offset != 0) rounded |= magnitude[index + 1] << (64 - offset);
    if (dropped != 0) {
      const unsigned guard = dropped - 1;
      const uint64_t bit = uint64_t{1} << (guard % 64);
      const uint64_t word = magnitude[guard / 64];
      bool sticky = (word & (bit - 1)) != 0;
      for (unsigned i = 0; !sticky && i < guard / 64; ++i)
        sticky = magnitude[i] != 0;
      if ((word & bit) && (sticky || (rounded & 1))) ++rounded;
    }
    const double value = std::ldexp(static_cast<double>(rounded),
                                    static_cast<int>(dropped) - 1074);
    return negative ? -value : value;
  }

 private:
  // 2098 magnitude bits cover DBL_MAX; spare bits cover addition before
  // overflow is checked and the sign in two's complement.
  using Words = std::array<uint64_t, 34>;
  Words words_{};

  void Apply(unsigned index, uint64_t part, bool negative) {
    while (part != 0 && index < words_.size()) {
      const uint64_t before = words_[index];
      const uint64_t after = negative ? before - part : before + part;
      words_[index++] = after;
      part = negative ? after > before : after < before;
    }
  }
};

// An exact prefix can round to DBL_MAX even when combining its two largest
// components overflows before a small opposite-sign component is counted.
// Track that rounding with error-free two-term sums when needed.
inline void CheckFsumTerm(std::vector<double>& components, double carry) {
  size_t kept = 0;
  for (double part : components) {
    const double merged = carry + part;
    if (std::isinf(merged))
      Fatal("OverflowError", "intermediate overflow in fsum");
    const double recovered_part = merged - carry;
    const double error =
        (carry - (merged - recovered_part)) + (part - recovered_part);
    if (error != 0.0) components[kept++] = error;
    carry = merged;
  }
  components.resize(kept);
  if (carry != 0.0) components.push_back(carry);
}

template <typename L>
double MathFsum(const L& items) {
  FsumUnits total;
  bool positive_inf = false, negative_inf = false, nan = false;
  const auto& values = items.vec();
  auto start = values.begin();
  std::optional<std::vector<double>> overflow_terms;
  for (auto it = start; it != values.end(); ++it) {
    const double value = static_cast<double>(*it);
    if (std::isfinite(value)) {
      total.Add(value);
      if (overflow_terms) {
        CheckFsumTerm(*overflow_terms, value);
      } else if (std::abs(total.Rounded()) >=
                 std::numeric_limits<double>::max()) {
        overflow_terms.emplace();
        for (auto previous = start; previous != it + 1; ++previous) {
          CheckFsumTerm(*overflow_terms, static_cast<double>(*previous));
        }
      }
    } else {
      total.Reset();
      start = it + 1;
      overflow_terms.reset();
      if (std::isnan(value))
        nan = true;
      else if (value < 0)
        negative_inf = true;
      else
        positive_inf = true;
    }
  }
  if (positive_inf && negative_inf) Fatal("ValueError", "-inf + inf in fsum");
  if (nan) return std::numeric_limits<double>::quiet_NaN();
  if (positive_inf || negative_inf)
    return std::copysign(std::numeric_limits<double>::infinity(),
                         negative_inf ? -1.0 : 1.0);
  return total.Rounded();
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_MATH_FSUM_H_
