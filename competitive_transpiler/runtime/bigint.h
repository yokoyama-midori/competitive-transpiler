// Arbitrary-precision integers (used only with --bigint).
//   BigInt: sign and magnitude (base 2^32 limbs), with Python int semantics
//   (floor division, two's-complement bit operations, CPython-compatible hash).
//   Int: a one-word value representing a Python int. The low bit is 1 for a
//   63-bit small integer, or 0 for a pointer to a reference-counted BigInt.
// Verified by standalone differential tests against Python int. When generated
// code defines COMPETITIVE_TRANSPILER_INT_PROMOTE, Int becomes this class.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_BIGINT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_BIGINT_H_
#include <stdexcept>
#include <string_view>
#include "prelude.h"

namespace rt {

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
namespace big {

// Raise a Python exception from an "ErrorName: message" string
[[noreturn]] inline void PyRaise(const char* what) {
  const std::string m = what;
  const size_t p = m.find(": ");
  if (p == std::string::npos) {
    if (m == "ZeroDivisionError")
      Fatal("ZeroDivisionError", "integer division or modulo by zero");
    Fatal(m.c_str(), "");
  }
  Fatal(m.substr(0, p).c_str(), m.substr(p + 2));
}

using Mag = std::vector<uint32_t>;  // Magnitude. Least-significant limb first;
                                    // no high zero limbs. Zero is empty.

constexpr size_t kKaratsubaThreshold = 32;

// ------------------------------------------------------------------
// Magnitude (unsigned) operations
inline void Trim(Mag& a) {
  while (!a.empty() && a.back() == 0) a.pop_back();
}

inline int CmpMag(const Mag& a, const Mag& b) {
  if (a.size() != b.size()) return a.size() < b.size() ? -1 : 1;
  for (size_t i = a.size(); i-- > 0;)
    if (a[i] != b[i]) return a[i] < b[i] ? -1 : 1;
  return 0;
}

inline Mag AddMag(const Mag& a, const Mag& b) {
  const Mag& x = a.size() >= b.size() ? a : b;
  const Mag& y = a.size() >= b.size() ? b : a;
  Mag r(x.size() + 1);
  uint64_t c = 0;
  for (size_t i = 0; i < x.size(); i++) {
    c += static_cast<uint64_t>(x[i]) + (i < y.size() ? y[i] : 0);
    r[i] = static_cast<uint32_t>(c);
    c >>= 32;
  }
  r[x.size()] = static_cast<uint32_t>(c);
  Trim(r);
  return r;
}

inline Mag SubMag(const Mag& a, const Mag& b) {  // a >= b
  Mag r(a.size());
  int64_t borrow = 0;
  for (size_t i = 0; i < a.size(); i++) {
    int64_t d = static_cast<int64_t>(a[i]) - (i < b.size() ? b[i] : 0) - borrow;
    borrow = d < 0;
    r[i] = static_cast<uint32_t>(d);
  }
  Trim(r);
  return r;
}

inline Mag MulSchool(const uint32_t* a, size_t na, const uint32_t* b,
                     size_t nb) {
  Mag r(na + nb, 0);
  for (size_t i = 0; i < na; i++) {
    uint64_t c = 0;
    const uint64_t ai = a[i];
    for (size_t j = 0; j < nb; j++) {
      c += ai * b[j] + r[i + j];
      r[i + j] = static_cast<uint32_t>(c);
      c >>= 32;
    }
    r[i + nb] = static_cast<uint32_t>(c);
  }
  Trim(r);
  return r;
}

inline Mag ShlLimbs(const Mag& a, size_t k) {
  if (a.empty()) return a;
  Mag r(k, 0);
  r.insert(r.end(), a.begin(), a.end());
  return r;
}

inline Mag MulMag(const Mag& a, const Mag& b);

// ------------------------------------------------------------------
// Multiplication of large numbers (NTT). Split limbs into 16-bit pieces and
// convolve with NTTs modulo two primes (998244353 and 469762049), then
// reconstruct with CRT. Each convolution term is below 2^32 * (number of terms)
// and fits the product of the two primes (about 2^58.7) when there are at most
// 2^26 terms).
constexpr size_t kNttThreshold =
    500;  // use NTT when the shorter operand has at least this many limbs

#if defined(__x86_64__) && defined(__GNUC__)
#define COMPETITIVE_TRANSPILER_NTT_AVX2 1
struct NttCpu {
  static bool Avx2() {
    static const bool v =
        __builtin_cpu_supports("avx2");  // use only when the CPU supports AVX2
    return v;
  }
};
#endif

template <uint32_t P, uint32_t G>
struct NttMod {
  static uint32_t Mul(uint32_t a, uint32_t b) {
    return static_cast<uint32_t>(static_cast<uint64_t>(a) * b % P);
  }
  static uint32_t Power(uint32_t a, uint64_t e) {
    uint32_t r = 1;
    while (e) {
      if (e & 1) r = Mul(r, a);
      a = Mul(a, a);
      e >>= 1;
    }
    return r;
  }
  struct Tables {
    std::vector<uint32_t> roots, shoup;
  };
  // Tables for transforms of size n (a power of two); built once and reused
  static const Tables& GetTables(size_t n, bool inv) {
    static std::vector<std::unique_ptr<Tables>> cache[2];
    size_t lg = 0;
    while ((size_t(1) << lg) < n) lg++;
    auto& c = cache[inv ? 1 : 0];
    if (c.size() <= lg) c.resize(lg + 1);
    if (!c[lg]) {
      std::unique_ptr<Tables> t(new Tables());
      t->roots.assign(n > 1 ? n : 2, 0);
      t->shoup.assign(n > 1 ? n : 2, 0);
      for (size_t len = 2; len <= n; len <<= 1) {
        const size_t half = len / 2;
        uint32_t root = Power(G, (P - 1) / len);
        if (inv) root = Power(root, P - 2);
        t->roots[half] = 1;
        for (size_t k = 1; k < half; k++)
          t->roots[half + k] = Mul(t->roots[half + k - 1], root);
        for (size_t k = 0; k < half; k++)
          t->shoup[half + k] = static_cast<uint32_t>(
              (static_cast<uint64_t>(t->roots[half + k]) << 32) / P);
      }
      c[lg] = std::move(t);
    }
    return *c[lg];
  }
  // Forward (inv false): convert frequency order to bit-reversed order
  // DIF (no permutation). Inverse (inv true): DIT restoring bit-reversed order
  // (without 1/N scaling). Using both in this order requires no permutation
  // (pointwise products are order-independent). a.size() is a power of two
  static void Transform(std::vector<uint32_t>& a, bool inv) {
    const size_t n = a.size();
    if (n < 2) return;
    const Tables& tb = GetTables(n, inv);
    uint32_t* data = a.data();
#if defined(COMPETITIVE_TRANSPILER_NTT_AVX2)
    if (n >= 16 && NttCpu::Avx2()) {
      if (!inv)
        ForwardAvx2(data, n, tb);
      else
        InverseAvx2(data, n, tb);
      return;
    }
#endif
    if (!inv)
      ForwardScalar(data, n, tb);
    else
      InverseScalar(data, n, tb);
  }

  // Shoup's method: t * w mod P with fixed w (result 0 <= v < 2P; w_shoup =
  // floor(w * 2^32 / P))
  static uint32_t Shoup(uint32_t t, uint32_t w, uint32_t ws) {
    return t * w -
           static_cast<uint32_t>((static_cast<uint64_t>(t) * ws) >> 32) * P;
  }
  static uint32_t Red(uint32_t x) {
    return std::min(x, x - P);
  }  // reduce x < 2P to 0..P-1 without a branch

  static void ForwardScalar(uint32_t* a, size_t n, const Tables& tb) {
    for (size_t len = n; len >= 2; len >>= 1) {
      const size_t half = len / 2;
      const uint32_t* w = tb.roots.data() + half;
      const uint32_t* ws = tb.shoup.data() + half;
      for (size_t i = 0; i < n; i += len) {
        uint32_t* lo = a + i;
        uint32_t* hi = lo + half;
        for (size_t k = 0; k < half; k++) {
          const uint32_t u = lo[k], v = hi[k];
          lo[k] = Red(u + v);
          hi[k] = Red(Shoup(u + P - v, w[k], ws[k]));
        }
      }
    }
  }
  static void InverseScalar(uint32_t* a, size_t n, const Tables& tb) {
    for (size_t len = 2; len <= n; len <<= 1) {
      const size_t half = len / 2;
      const uint32_t* w = tb.roots.data() + half;
      const uint32_t* ws = tb.shoup.data() + half;
      for (size_t i = 0; i < n; i += len) {
        uint32_t* lo = a + i;
        uint32_t* hi = lo + half;
        for (size_t k = 0; k < half; k++) {
          const uint32_t u = lo[k];
          const uint32_t t = Red(Shoup(hi[k], w[k], ws[k]));
          lo[k] = Red(u + t);
          hi[k] = Red(u + P - t);
        }
      }
    }
  }
#if defined(COMPETITIVE_TRANSPILER_NTT_AVX2)
  // Eight elements at a time; stages with half < 8 are scalar
  __attribute__((target("avx2"))) static __m256i Shoup8(__m256i t, __m256i w,
                                                        __m256i ws) {
    const __m256i p = _mm256_set1_epi32(static_cast<int>(P));
    __m256i even = _mm256_srli_epi64(_mm256_mul_epu32(t, ws),
                                     32);  // high 32 bits of even lanes
    __m256i odd = _mm256_mul_epu32(
        _mm256_srli_epi64(t, 32),
        _mm256_srli_epi64(
            ws, 32));  // products of odd lanes (high 32 bits land in odd lanes)
    __m256i q = _mm256_blend_epi32(even, odd, 0xAA);
    __m256i v =
        _mm256_sub_epi32(_mm256_mullo_epi32(t, w), _mm256_mullo_epi32(q, p));
    return v;  // 0 <= v < 2P
  }
  __attribute__((target("avx2"))) static __m256i Red8(__m256i x) {
    const __m256i p = _mm256_set1_epi32(static_cast<int>(P));
    return _mm256_min_epu32(x, _mm256_sub_epi32(x, p));
  }
  // Process one stage (count blocks of length len from a) with AVX2 (half
  // < 8 uses the scalar path)
  __attribute__((target("avx2"))) static void StageFwd(uint32_t* a, size_t len,
                                                       size_t count,
                                                       const Tables& tb) {
    const __m256i p = _mm256_set1_epi32(static_cast<int>(P));
    const size_t half = len / 2;
    const uint32_t* w = tb.roots.data() + half;
    const uint32_t* ws = tb.shoup.data() + half;
    for (size_t blk = 0; blk < count; blk++) {
      uint32_t* lo = a + blk * len;
      uint32_t* hi = lo + half;
      if (half < 8) {
        for (size_t k = 0; k < half; k++) {
          const uint32_t u = lo[k], v = hi[k];
          lo[k] = Red(u + v);
          hi[k] = Red(Shoup(u + P - v, w[k], ws[k]));
        }
        continue;
      }
      for (size_t k = 0; k < half; k += 8) {
        __m256i u =
            _mm256_loadu_si256(reinterpret_cast<const __m256i*>(lo + k));
        __m256i v =
            _mm256_loadu_si256(reinterpret_cast<const __m256i*>(hi + k));
        __m256i wk =
            _mm256_loadu_si256(reinterpret_cast<const __m256i*>(w + k));
        __m256i wsk =
            _mm256_loadu_si256(reinterpret_cast<const __m256i*>(ws + k));
        __m256i sum = Red8(_mm256_add_epi32(u, v));
        __m256i d = _mm256_sub_epi32(_mm256_add_epi32(u, p), v);
        _mm256_storeu_si256(reinterpret_cast<__m256i*>(lo + k), sum);
        _mm256_storeu_si256(reinterpret_cast<__m256i*>(hi + k),
                            Red8(Shoup8(d, wk, wsk)));
      }
    }
  }
  __attribute__((target("avx2"))) static void StageInv(uint32_t* a, size_t len,
                                                       size_t count,
                                                       const Tables& tb) {
    const __m256i p = _mm256_set1_epi32(static_cast<int>(P));
    const size_t half = len / 2;
    const uint32_t* w = tb.roots.data() + half;
    const uint32_t* ws = tb.shoup.data() + half;
    for (size_t blk = 0; blk < count; blk++) {
      uint32_t* lo = a + blk * len;
      uint32_t* hi = lo + half;
      if (half < 8) {
        for (size_t k = 0; k < half; k++) {
          const uint32_t u = lo[k];
          const uint32_t t = Red(Shoup(hi[k], w[k], ws[k]));
          lo[k] = Red(u + t);
          hi[k] = Red(u + P - t);
        }
        continue;
      }
      for (size_t k = 0; k < half; k += 8) {
        __m256i u =
            _mm256_loadu_si256(reinterpret_cast<const __m256i*>(lo + k));
        __m256i h =
            _mm256_loadu_si256(reinterpret_cast<const __m256i*>(hi + k));
        __m256i wk =
            _mm256_loadu_si256(reinterpret_cast<const __m256i*>(w + k));
        __m256i wsk =
            _mm256_loadu_si256(reinterpret_cast<const __m256i*>(ws + k));
        __m256i t = Red8(Shoup8(h, wk, wsk));
        _mm256_storeu_si256(reinterpret_cast<__m256i*>(lo + k),
                            Red8(_mm256_add_epi32(u, t)));
        _mm256_storeu_si256(reinterpret_cast<__m256i*>(hi + k),
                            Red8(_mm256_sub_epi32(_mm256_add_epi32(u, p), t)));
      }
    }
  }
  // For stages too large for cache (len > 4096), make one
  // pass over everything, then recurse on halves (avoid reading/writing
  // everything per stage)
  static constexpr size_t kBlock = 4096;
  __attribute__((target("avx2"))) static void ForwardRec(uint32_t* a,
                                                         size_t len,
                                                         const Tables& tb) {
    if (len <= kBlock) {
      for (size_t l = len; l >= 2; l >>= 1) StageFwd(a, l, len / l, tb);
      return;
    }
    StageFwd(a, len, 1, tb);
    ForwardRec(a, len / 2, tb);
    ForwardRec(a + len / 2, len / 2, tb);
  }
  __attribute__((target("avx2"))) static void InverseRec(uint32_t* a,
                                                         size_t len,
                                                         const Tables& tb) {
    if (len <= kBlock) {
      for (size_t l = 2; l <= len; l <<= 1) StageInv(a, l, len / l, tb);
      return;
    }
    InverseRec(a, len / 2, tb);
    InverseRec(a + len / 2, len / 2, tb);
    StageInv(a, len, 1, tb);
  }
  __attribute__((target("avx2"))) static void ForwardAvx2(uint32_t* a, size_t n,
                                                          const Tables& tb) {
    ForwardRec(a, n, tb);
  }
  __attribute__((target("avx2"))) static void InverseAvx2(uint32_t* a, size_t n,
                                                          const Tables& tb) {
    InverseRec(a, n, tb);
  }
#endif
};

// Build the NTT input (16-bit coefficients) of length n and apply forward
// transforms for the two primes. When multiplying the same number repeatedly,
// transform only once.
struct NttOperand {
  size_t n = 0;
  std::vector<uint32_t> f1, f2;
};

inline void NttPrepare(NttOperand& o, const Mag& x, size_t n) {
  using M1 = NttMod<998244353, 3>;
  using M2 = NttMod<469762049, 3>;
  o.n = n;
  o.f1.assign(n, 0);
  for (size_t i = 0; i < x.size(); i++) {
    o.f1[2 * i] = x[i] & 0xffff;
    o.f1[2 * i + 1] = x[i] >> 16;
  }
  o.f2 = o.f1;
  M1::Transform(o.f1, false);
  M2::Transform(o.f2, false);
}

inline size_t NttSizeFor(size_t limbs_a, size_t limbs_b) {
  size_t n = 1;
  while (n < (limbs_a + limbs_b) * 2) n <<= 1;
  return n;
}

// a * b. If bt is non-null, use the precomputed transform of b (when bt->n
// is sufficient for the product).
inline Mag MulNttImpl(const Mag& a, const Mag& b, const NttOperand* bt) {
  using M1 = NttMod<998244353, 3>;
  using M2 = NttMod<469762049, 3>;
  const uint32_t P1 = 998244353, P2 = 469762049;
  const size_t na = a.size() * 2,
               nb = b.size() * 2;  // number of 16-bit coefficients
  const size_t n =
      (bt && bt->n >= na + nb) ? bt->n : NttSizeFor(a.size(), b.size());
  if (bt && bt->n != n) bt = nullptr;
  std::vector<uint32_t> a1(n, 0);
  for (size_t i = 0; i < a.size(); i++) {
    a1[2 * i] = a[i] & 0xffff;
    a1[2 * i + 1] = a[i] >> 16;
  }
  std::vector<uint32_t> a2 = a1;
  M1::Transform(a1, false);
  M2::Transform(a2, false);
  NttOperand tmp;
  if (!bt) {
    NttPrepare(tmp, b, n);
    bt = &tmp;
  }
  for (size_t i = 0; i < n; i++) {
    a1[i] = M1::Mul(a1[i], bt->f1[i]);
    a2[i] = M2::Mul(a2[i], bt->f2[i]);
  }
  M1::Transform(a1, true);
  M2::Transform(a2, true);
  const uint32_t inv1 = M1::Power(static_cast<uint32_t>(n % P1), P1 - 2),
                 inv2 = M2::Power(static_cast<uint32_t>(n % P2), P2 - 2);
  const uint32_t p1_inv_p2 = M2::Power(P1 % P2, P2 - 2);
  // Combine 1/n with the CRT coefficient: x = x1 + P1 * ((x2 - x1) * P1^-1
  // mod P2)
  Mag r(a.size() + b.size() + 1, 0);
  uint64_t carry = 0;
  size_t out = 0;  // output position in 16-bit units
  for (size_t i = 0; i < na + nb; i++) {
    const uint32_t x1 = M1::Mul(a1[i], inv1), x2 = M2::Mul(a2[i], inv2);
    const uint32_t d =
        x2 + P2 - x1 % P2;  // x2 - (x1 mod P2) + P2. 0 < d < 2 * P2
    const uint32_t dm = d >= P2 ? d - P2 : d;
    uint32_t t = M2::Mul(dm, p1_inv_p2);
    const uint64_t x = x1 + static_cast<uint64_t>(P1) * t;  // 0 <= x < P1 * P2
    carry += x;
    const uint32_t piece = static_cast<uint32_t>(carry & 0xffff);
    carry >>= 16;
    r[out / 2] |= (out % 2) ? (piece << 16) : piece;
    out++;
  }
  while (carry) {
    r[out / 2] |= (out % 2) ? (static_cast<uint32_t>(carry & 0xffff) << 16)
                            : static_cast<uint32_t>(carry & 0xffff);
    carry >>= 16;
    out++;
  }
  Trim(r);
  return r;
}
inline Mag MulNtt(const Mag& a, const Mag& b) {
  return MulNttImpl(a, b, nullptr);
}

inline Mag SliceMag(const Mag& a, size_t lo, size_t hi) {  // limb [lo, hi)
  if (lo >= a.size()) return Mag();
  Mag r(a.begin() + lo, a.begin() + std::min(hi, a.size()));
  Trim(r);
  return r;
}

inline Mag MulMag(const Mag& a, const Mag& b) {
  if (a.empty() || b.empty()) return Mag();
  const size_t na = a.size(), nb = b.size();
  if (std::min(na, nb) < kKaratsubaThreshold)
    return MulSchool(a.data(), na, b.data(), nb);
  if (std::min(na, nb) >= kNttThreshold) return MulNtt(a, b);
  const size_t h = std::max(na, nb) / 2;
  if (std::min(na, nb) <= h) {  // Very different lengths: split the longer side
                                // by the shorter length
    const Mag& big = na >= nb ? a : b;
    const Mag& small = na >= nb ? b : a;
    Mag r;
    for (size_t lo = 0; lo < big.size(); lo += small.size()) {
      Mag part = MulMag(SliceMag(big, lo, lo + small.size()), small);
      r = AddMag(r, ShlLimbs(part, lo));
    }
    return r;
  }
  Mag a0 = SliceMag(a, 0, h), a1 = SliceMag(a, h, a.size());
  Mag b0 = SliceMag(b, 0, h), b1 = SliceMag(b, h, b.size());
  Mag z0 = MulMag(a0, b0);
  Mag z2 = MulMag(a1, b1);
  Mag z1 = SubMag(SubMag(MulMag(AddMag(a0, a1), AddMag(b0, b1)), z0), z2);
  return AddMag(AddMag(ShlLimbs(z2, 2 * h), ShlLimbs(z1, h)), z0);
}

inline void DivmodSmall(const Mag& a, uint32_t d, Mag& q, uint32_t& r) {
  q.assign(a.size(), 0);
  uint64_t rem = 0;
  for (size_t i = a.size(); i-- > 0;) {
    uint64_t cur = (rem << 32) | a[i];
    q[i] = static_cast<uint32_t>(cur / d);
    rem = cur % d;
  }
  Trim(q);
  r = static_cast<uint32_t>(rem);
}

inline Mag ShlBitsMag(const Mag& a, unsigned s,
                      size_t extra) {  // 0 <= s < 32; append extra high limbs
  Mag r(a.size() + extra, 0);
  if (s == 0) {
    std::copy(a.begin(), a.end(), r.begin());
    return r;
  }
  uint32_t carry = 0;
  for (size_t i = 0; i < a.size(); i++) {
    r[i] = (a[i] << s) | carry;
    carry = a[i] >> (32 - s);
  }
  if (extra) r[a.size()] = carry;
  return r;
}

// Knuth's algorithm D (Hacker's Delight form). b is nonzero
inline void DivmodKnuth(const Mag& a, const Mag& b, Mag& q, Mag& r) {
  if (CmpMag(a, b) < 0) {
    q.clear();
    r = a;
    return;
  }
  if (b.size() == 1) {
    uint32_t rr;
    DivmodSmall(a, b[0], q, rr);
    r.clear();
    if (rr) r.push_back(rr);
    return;
  }
  const unsigned s = __builtin_clz(b.back());
  Mag v = ShlBitsMag(b, s, 0);
  Mag u = ShlBitsMag(a, s, 1);
  const size_t n = v.size(), m = a.size() - n;
  q.assign(m + 1, 0);
  const uint64_t BASE = uint64_t(1) << 32;
  for (size_t jj = m + 1; jj-- > 0;) {
    const size_t j = jj;
    uint64_t num = (static_cast<uint64_t>(u[j + n]) << 32) | u[j + n - 1];
    uint64_t qhat = num / v[n - 1];
    uint64_t rhat = num - qhat * v[n - 1];
    while (qhat >= BASE || qhat * v[n - 2] > ((rhat << 32) | u[j + n - 2])) {
      qhat--;
      rhat += v[n - 1];
      if (rhat >= BASE) break;
    }
    int64_t borrow = 0;
    uint64_t carry = 0;
    for (size_t i = 0; i < n; i++) {
      uint64_t p = qhat * v[i] + carry;
      carry = p >> 32;
      int64_t t = static_cast<int64_t>(u[i + j]) - borrow -
                  static_cast<int64_t>(p & 0xffffffffu);
      u[i + j] = static_cast<uint32_t>(t);
      borrow = t < 0;
    }
    int64_t t =
        static_cast<int64_t>(u[j + n]) - borrow - static_cast<int64_t>(carry);
    u[j + n] = static_cast<uint32_t>(t);
    q[j] = static_cast<uint32_t>(qhat);
    if (t < 0) {  // subtracted too much: add one back
      q[j]--;
      uint64_t c = 0;
      for (size_t i = 0; i < n; i++) {
        c += static_cast<uint64_t>(u[i + j]) + v[i];
        u[i + j] = static_cast<uint32_t>(c);
        c >>= 32;
      }
      u[j + n] += static_cast<uint32_t>(c);
    }
  }
  Trim(q);
  r.assign(n, 0);
  if (s == 0) {
    for (size_t i = 0; i < n; i++) r[i] = u[i];
  } else {
    for (size_t i = 0; i < n; i++)
      r[i] = (u[i] >> s) | (static_cast<uint32_t>(u[i + 1]) << (32 - s));
  }
  Trim(r);
}

inline size_t BitLengthMag(const Mag& a) {
  if (a.empty()) return 0;
  return a.size() * 32 - __builtin_clz(a.back());
}

inline Mag ShlMag(const Mag& a, uint64_t n) {
  if (a.empty() || n == 0) return a;
  size_t limbs = n / 32;
  unsigned bits = n % 32;
  Mag r = ShlBitsMag(a, bits, 1);
  Trim(r);
  return ShlLimbs(r, limbs);
}

inline Mag ShrMag(const Mag& a, uint64_t n) {  // truncating
  size_t limbs = n / 32;
  unsigned bits = n % 32;
  if (limbs >= a.size()) return Mag();
  Mag r(a.size() - limbs);
  for (size_t i = 0; i < r.size(); i++) {
    uint64_t lo = a[i + limbs];
    uint64_t hi = (i + limbs + 1 < a.size()) ? a[i + limbs + 1] : 0;
    r[i] = static_cast<uint32_t>(((hi << 32) | lo) >> bits);
  }
  Trim(r);
  return r;
}

// ------------------------------------------------------------------
// Division of large numbers (Newton iteration). Compute X ~ B^(2k) / b (B =
// 2^32) by Newton iteration and estimate the quotient with multiplication
// alone. The error is a few units; finally compute the exact remainder and
// correct. Used only for large divisors and quotients (otherwise algorithm
// D).
constexpr size_t kNewtonDivThreshold =
    4000;  // divisor limb count must be at least this
constexpr size_t kNewtonDivThresholdCached =
    1000;  // minimum divisor limbs when a reusable reciprocal context exists
constexpr size_t kNewtonQuotMin =
    64;  // quotient limb count must be at least this

inline Mag ShrLimbs(const Mag& a, size_t k) {
  return k >= a.size()
             ? Mag()
             : Mag(a.begin() + static_cast<std::ptrdiff_t>(k), a.end());
}
inline Mag PowLimbs(size_t k) {
  Mag r(k + 1, 0);
  r[k] = 1;
  return r;
}  // B^k

// b has exactly k limbs with the top bit set. The result approximates B^(2k) /
// b (k + 1 limbs, error a few units).
inline Mag RecipMag(const Mag& b) {
  const size_t k = b.size();
  if (k <= 32) {
    Mag q, r;
    DivmodKnuth(PowLimbs(2 * k), b, q, r);
    return q;
  }
  const size_t h = k / 2 + 1;
  Mag xh = RecipMag(ShrLimbs(b, k - h));  // reciprocal of the top h limbs
  Mag x0 = ShlLimbs(xh, k - h);
  Mag t = MulMag(b, x0);  // ~ B^(2k)
  const Mag one = PowLimbs(2 * k);
  Mag x1;
  if (CmpMag(t, one) <= 0) {
    Mag e = SubMag(one, t);
    Trim(e);
    Mag d = ShrLimbs(MulMag(x0, e), 2 * k);
    x1 = AddMag(x0, d);
  } else {
    Mag e = SubMag(t, one);
    Trim(e);
    Mag d = AddMag(ShrLimbs(MulMag(x0, e), 2 * k), Mag{1});
    Trim(d);
    x1 = CmpMag(x0, d) > 0 ? SubMag(x0, d) : Mag();
  }
  Trim(x1);
  return x1;
}

// When dividing repeatedly by the same Divisor (decimal conversion), compute
// normalization and the reciprocal once.
struct NewtonDivisor {
  Mag b;        // divisor
  unsigned sh;  // left shift to set the top bit
  Mag bn;       // normalized Divisor (b << sh)
  Mag x;        // reciprocal of bn (B^(2nb) / bn)
  // NTT transforms of the multiplicands x and bn (built on first use)
  mutable NttOperand xt, bt;
  mutable bool prepared = false;
};
inline void MakeNewtonDivisor(NewtonDivisor& d, const Mag& b) {
  d.b = b;
  d.sh = __builtin_clz(b.back());
  d.bn = ShlBitsMag(b, d.sh, 0);
  d.x = RecipMag(d.bn);
}

// a.size() <= 2 * b.size() - 1, b.size() >= 2, quotient at least 2 limbs.
// Shift both left so the top bit is set. When cd
// exists and the quotient is long enough (the reciprocal covers the whole
// divisor), use cd normalization and reciprocal.
inline void DivmodNewtonCore(const Mag& a, const Mag& b, Mag& q, Mag& r,
                             const NewtonDivisor* cd = nullptr) {
  const size_t nb = b.size();
  const unsigned sh = cd ? cd->sh : __builtin_clz(b.back());
  Mag bn_local;
  if (!cd) bn_local = ShlBitsMag(b, sh, 0);
  const Mag& bn = cd ? cd->bn : bn_local;
  Mag an = ShlBitsMag(a, sh, 1);
  Trim(an);
  const size_t p = an.size() - nb + 1;  // quotient limb count (upper bound)
  const size_t k = std::min(nb, p + 2);
  const size_t drop = nb - k;
  Mag x_local;
  if (!(cd && k == nb)) x_local = RecipMag(ShrLimbs(bn, drop));
  const Mag& x = (cd && k == nb) ? cd->x : x_local;
  const Mag ah = ShrLimbs(an, drop);
  const bool use_cache = cd && k == nb && nb >= kNttThreshold;
  if (use_cache && !cd->prepared) {
    // Transform the multiplicand to hold q0 (at most p limbs) times ah (at most
    // 2 * nb limbs).
    NttPrepare(cd->xt, cd->x, NttSizeFor(2 * nb + 2, nb + 1));
    NttPrepare(cd->bt, cd->bn, NttSizeFor(nb + 2, nb));
    cd->prepared = true;
  }
  Mag q0 =
      ShrLimbs(use_cache ? MulNttImpl(ah, x, &cd->xt) : MulMag(ah, x), 2 * k);
  Trim(q0);
  // Correct using the exact remainder
  Mag t = use_cache ? MulNttImpl(q0, bn, &cd->bt) : MulMag(q0, bn);
  Trim(t);
  int guard = 0;
  while (CmpMag(t, an) > 0) {  // quotient too large
    q0 = SubMag(q0, Mag{1});
    Trim(q0);
    t = SubMag(t, bn);
    Trim(t);
    if (++guard > 64) {
      DivmodKnuth(a, b, q, r);
      return;
    }
  }
  Mag rem = SubMag(an, t);
  Trim(rem);
  while (CmpMag(rem, bn) >= 0) {  // quotient too small
    q0 = AddMag(q0, Mag{1});
    Trim(q0);
    rem = SubMag(rem, bn);
    Trim(rem);
    if (++guard > 64) {
      DivmodKnuth(a, b, q, r);
      return;
    }
  }
  q = std::move(q0);
  // Shift the remainder right by sh
  r.assign(rem.size(), 0);
  for (size_t i = 0; i < rem.size(); i++) {
    uint64_t cur =
        rem[i] |
        (i + 1 < rem.size() ? static_cast<uint64_t>(rem[i + 1]) << 32 : 0);
    r[i] = static_cast<uint32_t>(cur >> sh);
  }
  Trim(r);
}

inline void DivmodMag(const Mag& a, const Mag& b, Mag& q, Mag& r,
                      const NewtonDivisor* cd = nullptr) {
  const size_t nb = b.size(), na = a.size();
  if (nb < (cd ? kNewtonDivThresholdCached : kNewtonDivThreshold) ||
      na < nb + kNewtonQuotMin || CmpMag(a, b) < 0) {
    DivmodKnuth(a, b, q, r);
    return;
  }
  // For a long dividend, split into blocks the size of the divisor and divide
  // from the top (each block has at most 2 * nb - 1 limbs).
  q.assign(na, 0);
  Mag rem;
  size_t pos = na;
  while (pos > 0) {
    const size_t take = std::min(nb - 1, pos);
    pos -= take;
    Mag cur = ShlLimbs(rem, take);
    if (cur.size() < take) cur.resize(take, 0);
    for (size_t i = 0; i < take; i++) cur[i] = a[pos + i];
    Trim(cur);
    Mag qp;
    if (CmpMag(cur, b) < 0) {
      rem = std::move(cur);
    } else if (cur.size() < nb + 2 || cur.size() - nb + 1 < 2) {
      DivmodKnuth(cur, b, qp, rem);
    } else {
      DivmodNewtonCore(cur, b, qp, rem, cd);
    }
    for (size_t i = 0; i < qp.size(); i++) q[pos + i] = qp[i];
  }
  Trim(q);
  r = std::move(rem);
}

// ------------------------------------------------------------------
// String conversion helpers. A table of powers of base: base^(T * 2^j)
// is built by squaring when needed.
struct DigitPows {
  int base;
  static constexpr size_t T =
      2048;  // digit counts up to this use the naive conversion
  std::vector<Mag> p;
  std::vector<std::unique_ptr<NewtonDivisor>>
      dv;  // per-level divisor context (only large levels)
  explicit DigitPows(int b) : base(b) {}
  const NewtonDivisor* Divisor(size_t j) {
    if (Get(j).size() < kNewtonDivThresholdCached) return nullptr;
    while (dv.size() <= j) dv.emplace_back();
    if (!dv[j]) {
      dv[j].reset(new NewtonDivisor());
      MakeNewtonDivisor(*dv[j], Get(j));
    }
    return dv[j].get();
  }
  const Mag& Get(size_t j) {
    while (p.size() <= j) {
      if (p.empty()) {
        Mag r{1}, b{static_cast<uint32_t>(base)};
        for (size_t e = T; e; e >>= 1) {
          if (e & 1) r = MulMag(r, b);
          if (e > 1) b = MulMag(b, b);
        }
        p.push_back(std::move(r));
      } else {
        p.push_back(MulMag(p.back(), p.back()));
      }
    }
    return p[j];
  }
};

// Number of digits k fitting in one uint32_t (base^k <= 2^32)
inline int DigitsPerLimb(int base) {
  uint64_t c = base;
  int k = 1;
  while (c * base <= 0xffffffffull) {
    c *= base;
    k++;
  }
  return k;
}

// Convert digits d[0..n) (values 0..base-1) to Mag naively when n is small
inline Mag SmallDigitsToMag(const unsigned char* d, size_t n, int base) {
  const int k = DigitsPerLimb(base);
  Mag r;
  size_t i = 0;
  while (i < n) {
    size_t len = (i == 0 && n % k != 0) ? n % k : static_cast<size_t>(k);
    uint64_t v = 0, mult = 1;
    for (size_t t = 0; t < len; t++) {
      v = v * base + d[i + t];
      mult *= base;
    }
    uint64_t carry = v;
    for (size_t j = 0; j < r.size(); j++) {
      carry += static_cast<uint64_t>(r[j]) * mult;
      r[j] = static_cast<uint32_t>(carry);
      carry >>= 32;
    }
    while (carry) {
      r.push_back(static_cast<uint32_t>(carry));
      carry >>= 32;
    }
    i += len;
  }
  Trim(r);
  return r;
}

// Split digits into halves and compute first * base^m + second, with m = T *
// 2^j (number of digits in the second half). O(M(n) log n).
inline Mag DigitsToMag(const unsigned char* d, size_t n, DigitPows& P) {
  if (n <= DigitPows::T) return SmallDigitsToMag(d, n, P.base);
  size_t j = 0;
  while ((DigitPows::T << (j + 1)) < n) j++;
  const size_t m = DigitPows::T << j;
  Mag lo = DigitsToMag(d + (n - m), m, P);
  Mag hi = DigitsToMag(d, n - m, P);
  Mag r = AddMag(MulMag(hi, P.Get(j)), lo);
  Trim(r);
  return r;
}

// When the base is a power of two: one digit is bits wide. Just place bits
// (O(n)).
inline Mag Pow2DigitsToMag(const unsigned char* d, size_t n, int bits) {
  Mag r((n * bits + 31) / 32 + 1, 0);
  size_t pos = 0;
  for (size_t i = n; i-- > 0; pos += bits) {
    uint64_t v = static_cast<uint64_t>(d[i]) << (pos % 32);
    r[pos / 32] |= static_cast<uint32_t>(v);
    r[pos / 32 + 1] |= static_cast<uint32_t>(v >> 32);
  }
  Trim(r);
  return r;
}

inline int Pow2Bits(
    int base) {  // bit width if base is a power of two; otherwise 0
  switch (base) {
    case 2:
      return 1;
    case 4:
      return 2;
    case 8:
      return 3;
    case 16:
      return 4;
    case 32:
      return 5;
    default:
      return 0;
  }
}

// Write x as exactly nd base-base digits/characters (zero-padded on the left).
// x < base^nd. O(M(n) log n)
inline void MagToDigitsPadded(const Mag& x, size_t nd, DigitPows& P,
                              std::string& out) {
  static const char* digits = "0123456789abcdefghijklmnopqrstuvwxyz";
  if (nd <= DigitPows::T) {
    // Naively divide by the number of digits fitting in uint32_t
    const int k = DigitsPerLimb(P.base);
    uint32_t chunk = 1;
    for (int i = 0; i < k; i++) chunk *= P.base;
    std::string tmp;
    tmp.reserve(nd);
    Mag cur = x;
    while (tmp.size() < nd) {
      uint32_t r = 0;
      if (!cur.empty()) {
        Mag q;
        DivmodSmall(cur, chunk, q, r);
        cur = std::move(q);
      }
      for (int i = 0; i < k && tmp.size() < nd; i++) {
        tmp += digits[r % P.base];
        r /= P.base;
      }
    }
    std::reverse(tmp.begin(), tmp.end());
    out += tmp;
    return;
  }
  size_t j = 0;
  while ((DigitPows::T << (j + 1)) < nd) j++;
  const size_t m = DigitPows::T << j;
  Mag q, r;
  DivmodMag(x, P.Get(j), q, r, P.Divisor(j));
  MagToDigitsPadded(q, nd - m, P, out);
  MagToDigitsPadded(r, m, P, out);
}

// When the base is a power of two: just extract bits (O(n)).
inline std::string Pow2MagToString(const Mag& x, int bits) {
  static const char* digits = "0123456789abcdefghijklmnopqrstuvwxyz";
  size_t total = x.size() * 32 - (x.empty() ? 0 : __builtin_clz(x.back()));
  size_t nd = (total + bits - 1) / bits;
  std::string out;
  out.reserve(nd);
  for (size_t i = nd; i-- > 0;) {
    size_t pos = i * bits;
    uint64_t v = x[pos / 32] >> (pos % 32);
    if (pos % 32 + bits > 32 && pos / 32 + 1 < x.size())
      v |= static_cast<uint64_t>(x[pos / 32 + 1]) << (32 - pos % 32);
    out += digits[v & ((1u << bits) - 1)];
  }
  return out;
}

// ------------------------------------------------------------------ BigInt
class BigInt {
 public:
  bool neg = false;
  Mag mag;  // magnitude

  BigInt() {}
  BigInt(int64_t v) {  // NOLINT: allow implicit conversion
    neg = v < 0;
    uint64_t m =
        neg ? (~static_cast<uint64_t>(v) + 1) : static_cast<uint64_t>(v);
    while (m) {
      mag.push_back(static_cast<uint32_t>(m));
      m >>= 32;
    }
  }
  BigInt(int v) : BigInt(static_cast<int64_t>(v)) {}
  static BigInt FromU64(uint64_t m) {
    BigInt r;
    while (m) {
      r.mag.push_back(static_cast<uint32_t>(m));
      m >>= 32;
    }
    return r;
  }
  static BigInt Make(bool neg, Mag m) {
    Trim(m);
    BigInt r;
    r.neg = m.empty() ? false : neg;
    r.mag = std::move(m);
    return r;
  }

  bool IsZero() const { return mag.empty(); }
  int Sign() const { return mag.empty() ? 0 : (neg ? -1 : 1); }
  bool FitsI64() const {
    if (mag.size() > 2) return false;
    uint64_t m = 0;
    for (size_t i = mag.size(); i-- > 0;) m = (m << 32) | mag[i];
    return neg ? m <= (uint64_t(1) << 63) : m < (uint64_t(1) << 63);
  }
  int64_t ToI64() const {  // valid when FitsI64()
    uint64_t m = 0;
    for (size_t i = mag.size(); i-- > 0;) m = (m << 32) | mag[i];
    return neg ? static_cast<int64_t>(~m + 1) : static_cast<int64_t>(m);
  }
  size_t BitLength() const { return BitLengthMag(mag); }
  // (x >> k) & 1 (test bit k without allocation; negative numbers use infinite
  // two's-complement representation)
  int BitAt(uint64_t k) const {
    auto mag_bit = [&](uint64_t i) -> int {
      return i / 32 < mag.size() ? (mag[i / 32] >> (i % 32)) & 1 : 0;
    };
    if (!neg) return mag_bit(k);
    // The two's-complement bits of -m are the bits of (m - 1) inverted. m - 1
    // flips the lowest set bit of m and all lower bits.
    uint64_t tz = 0;
    while (tz / 32 < mag.size() && mag[tz / 32] == 0) tz += 32;
    while (!((mag[tz / 32] >> (tz % 32)) & 1)) tz++;
    int b = k < tz ? 1 : (k == tz ? 0 : mag_bit(k));
    return !b;
  }
  size_t BitCount() const {
    size_t c = 0;
    for (uint32_t x : mag) c += __builtin_popcount(x);
    return c;
  }

  // ---- comparison
  friend int Compare(const BigInt& a, const BigInt& b) {
    if (a.neg != b.neg) return a.neg ? -1 : 1;
    int c = CmpMag(a.mag, b.mag);
    return a.neg ? -c : c;
  }
  friend bool operator==(const BigInt& a, const BigInt& b) {
    return a.neg == b.neg && a.mag == b.mag;
  }
  friend bool operator!=(const BigInt& a, const BigInt& b) { return !(a == b); }
  friend bool operator<(const BigInt& a, const BigInt& b) {
    return Compare(a, b) < 0;
  }
  friend bool operator>(const BigInt& a, const BigInt& b) {
    return Compare(a, b) > 0;
  }
  friend bool operator<=(const BigInt& a, const BigInt& b) {
    return Compare(a, b) <= 0;
  }
  friend bool operator>=(const BigInt& a, const BigInt& b) {
    return Compare(a, b) >= 0;
  }

  // ---- arithmetic
  friend BigInt operator-(const BigInt& a) {
    BigInt r = a;
    if (!r.mag.empty()) r.neg = !r.neg;
    return r;
  }
  friend BigInt Abs(const BigInt& a) {
    BigInt r = a;
    r.neg = false;
    return r;
  }
  friend BigInt operator+(const BigInt& a, const BigInt& b) {
    if (a.neg == b.neg) return Make(a.neg, AddMag(a.mag, b.mag));
    int c = CmpMag(a.mag, b.mag);
    if (c == 0) return BigInt();
    return c > 0 ? Make(a.neg, SubMag(a.mag, b.mag))
                 : Make(b.neg, SubMag(b.mag, a.mag));
  }
  friend BigInt operator-(const BigInt& a, const BigInt& b) { return a + (-b); }
  friend BigInt operator*(const BigInt& a, const BigInt& b) {
    return Make(a.neg != b.neg, MulMag(a.mag, b.mag));
  }

  // Floor division (Python //, %, divmod). b == 0 raises std::domain_error
  static void FloorDivMod(const BigInt& a, const BigInt& b, BigInt& q,
                          BigInt& r) {
    if (b.IsZero()) PyRaise("ZeroDivisionError");
    Mag qm, rm;
    DivmodMag(a.mag, b.mag, qm, rm);
    q = Make(a.neg != b.neg, std::move(qm));  // truncation toward zero
    r = Make(a.neg, std::move(rm));
    if (!r.IsZero() &&
        (r.neg != b.neg)) {  // nonzero remainder with a different sign from the
                             // divisor: adjust to floor
      q = q - BigInt(1);
      r = r + b;
    }
  }
  friend BigInt operator/(const BigInt& a, const BigInt& b) {
    BigInt q, r;
    FloorDivMod(a, b, q, r);
    return q;
  }
  friend BigInt operator%(const BigInt& a, const BigInt& b) {
    BigInt q, r;
    FloorDivMod(a, b, q, r);
    return r;
  }

  // ---- shifts (as in Python; right shift is floor)
  friend BigInt operator<<(const BigInt& a, uint64_t n) {
    return Make(a.neg, ShlMag(a.mag, n));
  }
  friend BigInt operator>>(const BigInt& a, uint64_t n) {
    if (!a.neg) return Make(false, ShrMag(a.mag, n));
    // Negative: -(((|a| - 1) >> n) + 1)
    Mag m1 = SubMag(a.mag, Mag{1});
    return Make(true, AddMag(ShrMag(m1, n), Mag{1}));
  }

  // ---- bit operations (infinite-width two's complement)
  static Mag Twos(const BigInt& a,
                  size_t limbs) {  // sign-extended two's complement in the
                                   // given number of limbs
    Mag r(limbs, 0);
    for (size_t i = 0; i < a.mag.size() && i < limbs; i++) r[i] = a.mag[i];
    if (a.neg) {
      uint64_t c = 1;
      for (size_t i = 0; i < limbs; i++) {
        c += static_cast<uint32_t>(~r[i]);
        r[i] = static_cast<uint32_t>(c);
        c >>= 32;
      }
    }
    return r;
  }
  static BigInt FromTwos(Mag r) {  // negative when the top bit is 1
    bool negv = !r.empty() && (r.back() >> 31);
    if (negv) {
      uint64_t c = 1;
      for (size_t i = 0; i < r.size(); i++) {
        c += static_cast<uint32_t>(~r[i]);
        r[i] = static_cast<uint32_t>(c);
        c >>= 32;
      }
    }
    return Make(negv, std::move(r));
  }
  template <class F>
  static BigInt BitOp(const BigInt& a, const BigInt& b, F f) {
    if (!a.neg && !b.neg) {  // both nonnegative: compute limb by limb directly
                             // (no two's-complement conversion needed)
      const size_t na = a.mag.size(), nb = b.mag.size(), n = std::max(na, nb);
      Mag r(n);
      for (size_t i = 0; i < n; i++)
        r[i] = f(i < na ? a.mag[i] : 0, i < nb ? b.mag[i] : 0);
      Trim(r);
      return Make(false, std::move(r));
    }
    size_t limbs = std::max(a.mag.size(), b.mag.size()) + 1;
    Mag x = Twos(a, limbs), y = Twos(b, limbs);
    for (size_t i = 0; i < limbs; i++) x[i] = f(x[i], y[i]);
    return FromTwos(std::move(x));
  }
  friend BigInt operator&(const BigInt& a, const BigInt& b) {
    return BitOp(a, b, [](uint32_t x, uint32_t y) { return x & y; });
  }
  friend BigInt operator|(const BigInt& a, const BigInt& b) {
    return BitOp(a, b, [](uint32_t x, uint32_t y) { return x | y; });
  }
  friend BigInt operator^(const BigInt& a, const BigInt& b) {
    return BitOp(a, b, [](uint32_t x, uint32_t y) { return x ^ y; });
  }
  friend BigInt operator~(const BigInt& a) { return -a - BigInt(1); }

  // ---- powers
  static BigInt Pow(const BigInt& base, const BigInt& e) {  // e >= 0
    BigInt r(1), b = base;
    size_t n = e.BitLength();
    for (size_t i = 0; i < n; i++) {
      if ((e.mag[i / 32] >> (i % 32)) & 1) r = r * b;
      if (i + 1 < n) b = b * b;
    }
    return r;
  }
  static BigInt Gcd(BigInt a, BigInt b) {
    a.neg = b.neg = false;
    while (!b.IsZero()) {
      BigInt t = a % b;
      a = std::move(b);
      b = std::move(t);
    }
    return a;
  }
  // Extended Euclid: inverse of a modulo |m| (a value in [0, |m|)), or
  // std::domain_error
  static BigInt ModInv(const BigInt& a, const BigInt& m) {
    BigInt M = Abs(m), r0 = M, r1 = a % M, s0(0), s1(1);
    while (!r1.IsZero()) {
      BigInt q = r0 / r1;
      BigInt r2 = r0 - q * r1, s2 = s0 - q * s1;
      r0 = std::move(r1);
      r1 = std::move(r2);
      s0 = std::move(s1);
      s1 = std::move(s2);
    }
    if (!(r0 == BigInt(1)))
      PyRaise("ValueError: base is not invertible for the given modulus");
    return s0 % M;
  }
  static BigInt PowMod(const BigInt& base, const BigInt& e,
                       const BigInt& m) {  // Pow(base, e, m)
    if (m.IsZero()) PyRaise("ValueError: pow() 3rd argument cannot be 0");
    BigInt b = base % m, ee = e;
    if (e.neg) {
      b = ModInv(b, m) % m;
      ee = -e;
    }
    BigInt r = BigInt(1) % m;
    size_t n = ee.BitLength();
    for (size_t i = 0; i < n; i++) {
      if ((ee.mag[i / 32] >> (i % 32)) & 1) r = (r * b) % m;
      if (i + 1 < n) b = (b * b) % m;
    }
    return r;
  }
  static BigInt Isqrt(const BigInt& a) {  // a >= 0
    if (a.IsZero()) return BigInt();
    BigInt x = BigInt(1) << ((a.BitLength() + 1) / 2);
    for (;;) {
      BigInt y = (x + a / x) >> 1;
      if (y >= x) return x;
      x = std::move(y);
    }
  }

  // ---- strings
  std::string ToString(
      int base = 10) const {  // signed digit string (no prefix)
    if (mag.empty()) return "0";
    std::string out;
    if (const int pb = Pow2Bits(base)) {
      out = Pow2MagToString(mag, pb);
    } else {
      // Upper bound on digits (bit count * log(2) / log(base), with margin).
      // Leading zeros are stripped later
      const size_t bitlen = mag.size() * 32 - __builtin_clz(mag.back());
      const size_t nd =
          static_cast<size_t>(static_cast<double>(bitlen) * 0.6931471805599453 /
                              std::log(static_cast<double>(base))) +
          2;
      DigitPows P(base);
      out.reserve(nd + 1);
      MagToDigitsPadded(mag, nd, P, out);
      size_t z = 0;
      while (z + 1 < out.size() && out[z] == '0') z++;
      out.erase(0, z);
    }
    if (neg) out.insert(out.begin(), '-');
    return out;
  }
  // Python int(s, base): whitespace, sign, underscores, and prefix (when base
  // is 0 or matches). Invalid input raises std::invalid_argument
  static BigInt FromString(std::string_view s, int base = 10) {
    auto bad = [&]() { PyRaise("ValueError: invalid literal for int()"); };
    size_t i = 0, n = s.size();
    auto is_space = [](char c) {
      return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\f' ||
             c == '\v';
    };
    while (i < n && is_space(s[i])) i++;
    while (n > i && is_space(s[n - 1])) n--;
    bool negv = false;
    if (i < n && (s[i] == '+' || s[i] == '-')) {
      negv = s[i] == '-';
      i++;
    }
    if (i + 1 < n && s[i] == '0') {
      char c = s[i + 1] | 0x20;
      int pb = c == 'x' ? 16 : c == 'o' ? 8 : c == 'b' ? 2 : 0;
      if (pb && (base == 0 || base == pb)) {
        base = pb;
        i += 2;
        if (i < n && s[i] == '_') i++;
      }
    }
    if (base == 0) base = 10;
    if (i >= n) bad();
    BigInt r;
    bool prev_us = true;              // a leading underscore is invalid
    std::vector<unsigned char> digs;  // digit values
    digs.reserve(n - i);
    for (; i < n; i++) {
      char c = s[i];
      if (c == '_') {
        if (prev_us) bad();
        prev_us = true;
        continue;
      }
      int d = (c >= '0' && c <= '9')                     ? c - '0'
              : ((c | 0x20) >= 'a' && (c | 0x20) <= 'z') ? (c | 0x20) - 'a' + 10
                                                         : 99;
      if (d >= base) bad();
      prev_us = false;
      digs.push_back(static_cast<unsigned char>(d));
    }
    if (const int pb = Pow2Bits(base)) {
      r.mag = Pow2DigitsToMag(digs.data(), digs.size(), pb);
    } else {
      DigitPows pows(base);
      r.mag = DigitsToMag(digs.data(), digs.size(), pows);
    }
    if (prev_us) bad();
    r.neg = negv && !r.mag.empty();
    return r;
  }

  // ---- Hash (CPython-compatible: remainder modulo 2^61 - 1; negatives get a
  // sign; -1 is -2)
  int64_t Hash() const {
    const uint64_t P = (uint64_t(1) << 61) - 1;
    uint64_t acc = 0;
    for (size_t i = 0; i < mag.size(); i++) {
      unsigned sh = (32 * i) % 61;
      unsigned __int128 v = static_cast<unsigned __int128>(mag[i]) << sh;
      acc =
          static_cast<uint64_t>((static_cast<unsigned __int128>(acc) + v) % P);
    }
    int64_t h = static_cast<int64_t>(acc);
    if (neg) h = -h;
    if (h == -1) h = -2;
    return h;
  }

  // ---- conversion to/from float
  double ToDouble()
      const {  // round to nearest even; too large raises std::overflow_error
    size_t n = BitLength();
    if (n == 0) return 0.0;
    double v;
    if (n <= 64) {
      uint64_t m = 0;
      for (size_t i = mag.size(); i-- > 0;) m = (m << 32) | mag[i];
      v = static_cast<double>(m);
    } else {
      Mag top = ShrMag(mag, n - 64);
      uint64_t m =
          (static_cast<uint64_t>(top.size() > 1 ? top[1] : 0) << 32) | top[0];
      bool sticky = false;
      size_t drop = n - 64;
      for (size_t i = 0; i < drop / 32 && !sticky; i++) sticky = mag[i] != 0;
      if (!sticky && drop % 32)
        sticky = (mag[drop / 32] & ((uint32_t(1) << (drop % 32)) - 1)) != 0;
      if (sticky) m |= 1;
      v = std::ldexp(static_cast<double>(m), static_cast<int>(drop));
    }
    if (std::isinf(v))
      PyRaise("OverflowError: int too large to convert to float");
    return neg ? -v : v;
  }
  static BigInt FromDouble(double d) {  // int(d): truncate toward zero; nan
                                        // and inf raise std::domain_error
    if (std::isnan(d) || std::isinf(d))
      PyRaise("ValueError: cannot convert float to integer");
    bool negv = d < 0;
    d = std::fabs(std::trunc(d));
    if (d < 1) return BigInt();
    int e;
    double f = std::frexp(d, &e);  // d = f * 2^e, 0.5 <= f < 1
    uint64_t m = static_cast<uint64_t>(std::ldexp(f, 53));  // 53-bit mantissa
    BigInt r = FromU64(m);
    int sh = e - 53;
    r = sh >= 0 ? (r << static_cast<uint64_t>(sh))
                : (r >> static_cast<uint64_t>(-sh));
    r.neg = negv && !r.mag.empty();
    return r;
  }
};

// Int: Python int with --bigint. A one-word (8-byte) value w.
//   Low bit 1: a small integer (63-bit; the value is w arithmetic-shifted
//   right by one). Low bit 0:
//   a pointer to a large integer (reference-counted BigInt).
// Invariant: heap values do not fit in 63
// bits (anything that fits is always held as a small integer).

class Int {
  using word = uintptr_t;
  struct Rep {
    int64_t refc;
    BigInt v;
  };
  word w_;

  __attribute__((always_inline)) inline static bool FitsSmall(int64_t v) {
    return v >= -(int64_t(1) << 62) && v < (int64_t(1) << 62);
  }
  __attribute__((always_inline)) inline static word MkSmall(int64_t v) {
    return (static_cast<word>(v) << 1) | 1;
  }
  __attribute__((always_inline)) inline bool Small() const { return w_ & 1; }
  __attribute__((always_inline)) inline int64_t Sv() const {
    return static_cast<int64_t>(w_) >> 1;
  }
  __attribute__((always_inline)) inline Rep* RepPtr() const {
    return reinterpret_cast<Rep*>(w_);
  }
  __attribute__((always_inline)) inline void Retain() const {
    if (!(w_ & 1)) ++RepPtr()->refc;
  }
  // Keep a few freed Reps and reuse them on the next allocation (avoid malloc
  // for repeated 64-128 bit values). Cached Reps keep their limb array
  // capacity.
  static std::vector<Rep*>& Pool() {
    static std::vector<Rep*> p;
    return p;
  }
  static Rep* AllocRep() {
    auto& p = Pool();
    if (p.empty()) return new Rep{1, BigInt()};
    Rep* r = p.back();
    p.pop_back();
    r->refc = 1;
    return r;
  }
  static void FreeRep(Rep* r) {
    auto& p = Pool();
    if (p.size() < 4096 && r->v.mag.capacity() <= 64) {
      r->v.mag.clear();
      r->v.neg = false;
      p.push_back(r);
    } else {
      delete r;
    }
  }
  __attribute__((always_inline)) inline void Release() {
    if (!(w_ & 1) && --RepPtr()->refc == 0) FreeRep(RepPtr());
  }
  __attribute__((always_inline)) inline static Int Raw(word w) {
    Int r;
    r.w_ = w;
    return r;
  }

  // Extract a value fitting a signed 128-bit integer (absolute value below
  // 2^127) to perform 64-128 bit arithmetic without creating a BigInt.
  bool Get128(__int128& out) const {
    if (Small()) {
      out = Sv();
      return true;
    }
    const BigInt& b = RepPtr()->v;
    const size_t n = b.mag.size();
    if (n > 4 || (n == 4 && (b.mag[3] >> 31))) return false;
    unsigned __int128 v = 0;
    for (size_t i = n; i-- > 0;) v = (v << 32) | b.mag[i];
    out = b.neg ? -static_cast<__int128>(v) : static_cast<__int128>(v);
    return true;
  }
  static Int From128(__int128 v) {
    if (v >= -(static_cast<__int128>(1) << 62) &&
        v < (static_cast<__int128>(1) << 62))
      return Raw(MkSmall(static_cast<int64_t>(v)));
    const bool neg = v < 0;
    unsigned __int128 m = neg ? (static_cast<unsigned __int128>(0) -
                                 static_cast<unsigned __int128>(v))
                              : static_cast<unsigned __int128>(v);
    Rep* rp = AllocRep();
    rp->v.neg = neg;
    while (m) {
      rp->v.mag.push_back(static_cast<uint32_t>(m));
      m >>= 32;
    }
    Int r;
    r.w_ = reinterpret_cast<word>(
        rp);  // outside the small-integer range, so the invariant holds
    return r;
  }

  // For a small integer, put a BigInt
  // in tmp and return it; for a large integer, return the reference as-is
  const BigInt& Big(BigInt& tmp) const {
    if (Small()) {
      tmp = BigInt(Sv());
      return tmp;
    }
    return RepPtr()->v;
  }

 public:
  __attribute__((always_inline)) inline Int() : w_(1) {}
  __attribute__((always_inline)) inline Int(
      int64_t v) {  // NOLINT: allow implicit conversion
    if (FitsSmall(v)) {
      w_ = MkSmall(v);
      return;
    }
    Rep* rp = AllocRep();
    rp->v = BigInt(v);
    w_ = reinterpret_cast<word>(rp);
  }
  __attribute__((always_inline)) inline Int(int v)
      : Int(static_cast<int64_t>(v)) {}
  Int(BigInt b) {  // NOLINT: use a small integer when it fits in 63 bits
    if (b.FitsI64()) {
      int64_t v = b.ToI64();
      if (FitsSmall(v)) {
        w_ = MkSmall(v);
        return;
      }
    }
    Rep* rp = AllocRep();
    rp->v = std::move(b);
    w_ = reinterpret_cast<word>(rp);
  }
  __attribute__((always_inline)) inline Int(const Int& o) : w_(o.w_) {
    Retain();
  }
  __attribute__((always_inline)) inline Int(Int&& o) noexcept : w_(o.w_) {
    o.w_ = 1;
  }
  __attribute__((always_inline)) inline Int& operator=(const Int& o) {
    o.Retain();
    Release();
    w_ = o.w_;
    return *this;
  }
  __attribute__((always_inline)) inline Int& operator=(Int&& o) noexcept {
    if (this != &o) {
      Release();
      w_ = o.w_;
      o.w_ = 1;
    }
    return *this;
  }
  __attribute__((always_inline)) inline ~Int() { Release(); }

  // Explicit conversions:
  // (double)x, (int64_t)x, static_cast<size_t>(x), (bool)x. Out-of-range values
  // raise OverflowError
  template <typename T, typename = std::enable_if_t<std::is_arithmetic_v<T>>>
  explicit operator T() const {
    if constexpr (std::is_same_v<T, bool>)
      return !IsZero();
    else if constexpr (std::is_floating_point_v<T>)
      return static_cast<T>(ToDouble());
    else
      return static_cast<T>(CheckedI64());
  }

  __attribute__((always_inline)) inline bool IsSmall() const { return Small(); }
  __attribute__((always_inline)) inline bool IsZero() const { return w_ == 1; }
  __attribute__((always_inline)) inline int Sign() const {
    if (Small()) return Sv() < 0 ? -1 : (Sv() > 0 ? 1 : 0);
    return RepPtr()->v.Sign();
  }
  BigInt ToBig() const {
    BigInt t;
    return Big(t);
  }
  __attribute__((always_inline)) inline bool FitsI64() const {
    return Small() || RepPtr()->v.FitsI64();
  }
  __attribute__((always_inline)) inline int64_t ToI64() const {
    return Small() ? Sv() : RepPtr()->v.ToI64();
  }  // valid when FitsI64()

  // ---- arithmetic
  friend __attribute__((always_inline)) inline Int operator+(const Int& a,
                                                             const Int& b) {
    if (a.w_ & b.w_ & 1) {
      int64_t r;
      if (!__builtin_add_overflow(static_cast<int64_t>(a.w_),
                                  static_cast<int64_t>(b.w_ - 1), &r))
        return Raw(static_cast<word>(r));
    }
    return AddSlow(a, b);
  }
  friend __attribute__((always_inline)) inline Int operator-(const Int& a,
                                                             const Int& b) {
    if (a.w_ & b.w_ & 1) {
      int64_t r;
      if (!__builtin_sub_overflow(static_cast<int64_t>(a.w_),
                                  static_cast<int64_t>(b.w_ - 1), &r))
        return Raw(static_cast<word>(r));
    }
    return SubSlow(a, b);
  }
  friend __attribute__((always_inline)) inline Int operator*(const Int& a,
                                                             const Int& b) {
    if (a.w_ & b.w_ & 1) {
      int64_t r;
      if (!__builtin_mul_overflow(a.Sv(), static_cast<int64_t>(b.w_ - 1), &r))
        return Raw(static_cast<word>(r) | 1);
    }
    return MulSlow(a, b);
  }
  friend Int operator-(const Int& a) {
    if (a.Small())
      return Int(-a.Sv());  // -(-2^62) does not fit a small integer;
                            // Int(int64_t) handles it
    return Int(-a.RepPtr()->v);
  }
  friend Int Abs(const Int& a) { return a.Sign() < 0 ? -a : a; }
  // A small dividend cannot overflow int64_t even when divided by -1.
  // Leave both results unboxed so callers construct only the Int they need.
  static __attribute__((always_inline)) inline std::pair<int64_t, int64_t>
  SmallFloorDivMod(int64_t x, int64_t y) {
    if (y == 0) PyRaise("ZeroDivisionError");
    int64_t q = x / y, r = x % y;
    if (r != 0 && ((r < 0) != (y < 0))) {
      --q;
      r += y;
    }
    return {q, r};
  }
  static void FloorDivMod(const Int& a, const Int& b, Int& q, Int& r) {
    if (a.Small() && b.Small()) {
      const auto [qq, rr] = SmallFloorDivMod(a.Sv(), b.Sv());
      q = Int(qq);
      r = Int(rr);
      return;
    }
    if (b.IsZero()) PyRaise("ZeroDivisionError");
    __int128 x128, y128;
    if (a.Get128(x128) && b.Get128(y128)) {
      __int128 qq = x128 / y128, rr = x128 % y128;
      if (rr != 0 && ((rr < 0) != (y128 < 0))) {
        qq--;
        rr += y128;
      }
      q = From128(qq);
      r = From128(rr);
      return;
    }
    BigInt t1, t2, bq, br;
    BigInt::FloorDivMod(a.Big(t1), b.Big(t2), bq, br);
    q = Int(std::move(bq));
    r = Int(std::move(br));
  }
  friend __attribute__((always_inline)) inline Int operator/(const Int& a,
                                                             const Int& b) {
    if (a.Small() && b.Small())
      return Int(SmallFloorDivMod(a.Sv(), b.Sv()).first);
    Int q, r;
    FloorDivMod(a, b, q, r);
    return q;
  }
  friend __attribute__((always_inline)) inline Int operator%(const Int& a,
                                                             const Int& b) {
    if (a.Small() && b.Small())
      return Int(SmallFloorDivMod(a.Sv(), b.Sv()).second);
    Int q, r;
    FloorDivMod(a, b, q, r);
    return r;
  }

  // ---- comparison
  friend int Compare(const Int& a, const Int& b) {
    if (a.w_ & b.w_ & 1) {
      int64_t x = static_cast<int64_t>(a.w_), y = static_cast<int64_t>(b.w_);
      return (x > y) - (x < y);
    }
    // Large integers are outside the small-integer range (invariant), so the
    // sign decides
    if (a.Small()) return b.RepPtr()->v.Sign() > 0 ? -1 : 1;
    if (b.Small()) return a.RepPtr()->v.Sign() > 0 ? 1 : -1;
    return Compare(a.RepPtr()->v, b.RepPtr()->v);
  }
  friend __attribute__((always_inline)) inline bool operator==(const Int& a,
                                                               const Int& b) {
    if (a.w_ & b.w_ & 1) return a.w_ == b.w_;
    if (a.Small() != b.Small())
      return false;  // invariant: a large integer never equals a small one
    return a.RepPtr()->v == b.RepPtr()->v;
  }
  friend __attribute__((always_inline)) inline bool operator!=(const Int& a,
                                                               const Int& b) {
    return !(a == b);
  }
  friend __attribute__((always_inline)) inline bool operator<(const Int& a,
                                                              const Int& b) {
    if (a.w_ & b.w_ & 1)
      return static_cast<int64_t>(a.w_) < static_cast<int64_t>(b.w_);
    return Compare(a, b) < 0;
  }
  friend __attribute__((always_inline)) inline bool operator>(const Int& a,
                                                              const Int& b) {
    return b < a;
  }
  friend __attribute__((always_inline)) inline bool operator<=(const Int& a,
                                                               const Int& b) {
    return !(b < a);
  }
  friend __attribute__((always_inline)) inline bool operator>=(const Int& a,
                                                               const Int& b) {
    return !(a < b);
  }

  // ---- shifts and bit operations
  friend Int operator<<(const Int& a, const Int& n) {
    if (n.Sign() < 0) PyRaise("ValueError: negative shift count");
    if (a.IsZero()) return Int();
    if (!n.Small() || n.Sv() > (int64_t(1) << 40))
      PyRaise("OverflowError: shift count too large");
    uint64_t c = static_cast<uint64_t>(n.Sv());
    if (a.Small() && c < 62) {
      int64_t v = a.Sv();
      int64_t r = static_cast<int64_t>(static_cast<uint64_t>(v) << c);
      if ((r >> c) == v)
        return Int(r);  // Int(int64_t) decides whether it fits in 63 bits
    }
    __int128 x;
    if (c < 126 &&
        a.Get128(x)) {  // if it fits in 128 bits, avoid creating a BigInt
      const __int128 lim = static_cast<__int128>(1) << (126 - c);
      if (x > -lim && x < lim)
        return From128(
            static_cast<__int128>(static_cast<unsigned __int128>(x) << c));
    }
    BigInt t;
    return Int(a.Big(t) << c);
  }
  friend Int operator>>(const Int& a, const Int& n) {
    if (n.Sign() < 0) PyRaise("ValueError: negative shift count");
    if (a.IsZero()) return Int();
    if (!n.Small())
      return a.Sign() < 0 ? Int(-1)
                          : Int();  // huge shift: 0 (or -1 when negative)
    uint64_t c = static_cast<uint64_t>(n.Sv());
    if (a.Small()) return Int(a.Sv() >> (c > 63 ? 63 : c));
    __int128 x;
    if (a.Get128(x)) return From128(x >> (c > 127 ? 127 : c));
    BigInt t;
    return Int(a.Big(t) >> c);
  }
  friend __attribute__((always_inline)) inline Int operator&(const Int& a,
                                                             const Int& b) {
    if (a.w_ & b.w_ & 1)
      return Raw(a.w_ & b.w_);  // signed 63-bit AND works on the encoding as-is
    __int128 x, y;
    if (a.Get128(x) && b.Get128(y)) return From128(x & y);
    BigInt t1, t2;
    return Int(a.Big(t1) & b.Big(t2));
  }
  friend __attribute__((always_inline)) inline Int operator|(const Int& a,
                                                             const Int& b) {
    if (a.w_ & b.w_ & 1) return Raw(a.w_ | b.w_);
    __int128 x, y;
    if (a.Get128(x) && b.Get128(y)) return From128(x | y);
    BigInt t1, t2;
    return Int(a.Big(t1) | b.Big(t2));
  }
  friend __attribute__((always_inline)) inline Int operator^(const Int& a,
                                                             const Int& b) {
    if (a.w_ & b.w_ & 1) return Raw((a.w_ ^ b.w_) | 1);
    __int128 x, y;
    if (a.Get128(x) && b.Get128(y)) return From128(x ^ y);
    BigInt t1, t2;
    return Int(a.Big(t1) ^ b.Big(t2));
  }
  void AssignBitOp(const Int& other, char op) {
    if (Small() || RepPtr()->refc != 1 ||
        (!other.Small() && RepPtr() == other.RepPtr()) || RepPtr()->v.neg ||
        other.Sign() < 0) {
      if (op == '&') {
        *this = *this & other;
      } else if (op == '|') {
        *this = *this | other;
      } else {
        *this = *this ^ other;
      }
      return;
    }
    BigInt temporary;
    const BigInt& rhs = other.Big(temporary);
    Mag& left = RepPtr()->v.mag;
    const Mag& right = rhs.mag;
    const size_t common = std::min(left.size(), right.size());
    if (op == '&') {
      for (size_t i = 0; i < common; ++i) left[i] &= right[i];
      left.resize(common);
    } else {
      left.resize(std::max(left.size(), right.size()), 0);
      if (op == '|') {
        for (size_t i = 0; i < right.size(); ++i) left[i] |= right[i];
      } else {
        for (size_t i = 0; i < right.size(); ++i) left[i] ^= right[i];
      }
    }
    Trim(left);
    if (RepPtr()->v.FitsI64()) {
      int64_t value = RepPtr()->v.ToI64();
      if (FitsSmall(value)) *this = Int(value);
    }
  }
  void AssignArithmetic(const Int& other, char op) {
    if (Small() || RepPtr()->refc != 1 ||
        (!other.Small() && RepPtr() == other.RepPtr())) {
      if (op == '+') {
        *this = *this + other;
      } else if (op == '-') {
        *this = *this - other;
      } else {
        *this = *this * other;
      }
      return;
    }
    if (other.Small()) {
      __int128 a, result;
      if (Get128(a)) {
        const __int128 b = other.Sv();
        const bool overflow = op == '+' ? __builtin_add_overflow(a, b, &result)
                              : op == '-'
                                  ? __builtin_sub_overflow(a, b, &result)
                                  : __builtin_mul_overflow(a, b, &result);
        if (!overflow) {
          if (result >= -(static_cast<__int128>(1) << 62) &&
              result < (static_cast<__int128>(1) << 62)) {
            *this = Int(static_cast<int64_t>(result));
          } else {
            const bool neg = result < 0;
            unsigned __int128 magnitude =
                neg ? static_cast<unsigned __int128>(0) -
                          static_cast<unsigned __int128>(result)
                    : static_cast<unsigned __int128>(result);
            Mag& limbs = RepPtr()->v.mag;
            size_t index = 0;
            while (magnitude) {
              if (index == limbs.size()) limbs.push_back(0);
              limbs[index++] = static_cast<uint32_t>(magnitude);
              magnitude >>= 32;
            }
            limbs.resize(index);
            RepPtr()->v.neg = neg;
          }
          return;
        }
      }
    }
    BigInt temporary;
    const BigInt& rhs = other.Big(temporary);
    BigInt& value = RepPtr()->v;
    Mag& left = value.mag;
    const Mag& right = rhs.mag;
    if (op == '*') {
      if (right.size() > 1) {
        *this = *this * other;
        return;
      }
      if (right.empty()) {
        *this = Int(0);
        return;
      }
      uint64_t carry = 0;
      for (uint32_t& limb : left) {
        carry += static_cast<uint64_t>(limb) * right[0];
        limb = static_cast<uint32_t>(carry);
        carry >>= 32;
      }
      if (carry) left.push_back(static_cast<uint32_t>(carry));
      value.neg = value.neg != rhs.neg;
    } else {
      const bool rhs_negative = rhs.neg != (op == '-');
      if (value.neg == rhs_negative || right.empty()) {
        const size_t n = std::max(left.size(), right.size());
        left.resize(n, 0);
        uint64_t carry = 0;
        for (size_t i = 0; i < n; ++i) {
          carry += static_cast<uint64_t>(left[i]) +
                   (i < right.size() ? right[i] : 0);
          left[i] = static_cast<uint32_t>(carry);
          carry >>= 32;
        }
        if (carry) left.push_back(static_cast<uint32_t>(carry));
      } else {
        const int cmp = CmpMag(left, right);
        const bool reverse = cmp < 0;
        if (reverse) left.resize(right.size(), 0);
        int64_t borrow = 0;
        for (size_t i = 0; i < left.size(); ++i) {
          const int64_t a = left[i];
          const int64_t b = i < right.size() ? right[i] : 0;
          const int64_t difference = (reverse ? b - a : a - b) - borrow;
          left[i] = static_cast<uint32_t>(difference);
          borrow = difference < 0;
        }
        if (reverse) value.neg = rhs_negative;
      }
    }
    Trim(left);
    if (value.FitsI64()) {
      int64_t result = value.ToI64();
      if (FitsSmall(result)) *this = Int(result);
    }
  }
  void AssignShift(const Int& count, bool left_shift) {
    if (Small() || RepPtr()->refc != 1 || RepPtr()->v.neg) {
      *this = left_shift ? *this << count : *this >> count;
      return;
    }
    const uint64_t shift = static_cast<uint64_t>(count.ToI64());
    const size_t words = static_cast<size_t>(shift / 32);
    const unsigned bits = static_cast<unsigned>(shift % 32);
    Mag& mag = RepPtr()->v.mag;
    const size_t old_size = mag.size();
    if (left_shift) {
      mag.resize(old_size + words + (bits != 0), 0);
      for (size_t i = old_size; i-- > 0;) mag[i + words] = mag[i];
      std::fill(mag.begin(), mag.begin() + words, 0);
      if (bits != 0) {
        uint64_t carry = 0;
        for (size_t i = words; i < old_size + words; ++i) {
          carry |= static_cast<uint64_t>(mag[i]) << bits;
          mag[i] = static_cast<uint32_t>(carry);
          carry >>= 32;
        }
        mag[old_size + words] = static_cast<uint32_t>(carry);
      }
    } else {
      if (words >= old_size) {
        *this = Int(0);
        return;
      }
      const size_t size = old_size - words;
      for (size_t i = 0; i < size; ++i) {
        uint64_t value = mag[i + words];
        if (i + words + 1 < old_size)
          value |= static_cast<uint64_t>(mag[i + words + 1]) << 32;
        mag[i] = static_cast<uint32_t>(value >> bits);
      }
      mag.resize(size);
    }
    Trim(mag);
    if (RepPtr()->v.FitsI64()) {
      int64_t value = RepPtr()->v.ToI64();
      if (FitsSmall(value)) *this = Int(value);
    }
  }
  void AssignDivMod(const Int& divisor, bool modulo) {
    if (Small() || RepPtr()->refc != 1 || RepPtr()->v.neg || !divisor.Small() ||
        divisor.Sv() <= 0 || static_cast<uint64_t>(divisor.Sv()) > UINT32_MAX) {
      *this = modulo ? *this % divisor : *this / divisor;
      return;
    }
    const uint32_t d = static_cast<uint32_t>(divisor.Sv());
    Mag& mag = RepPtr()->v.mag;
    uint64_t remainder = 0;
    for (size_t i = mag.size(); i-- > 0;) {
      const uint64_t current = (remainder << 32) | mag[i];
      if (!modulo) mag[i] = static_cast<uint32_t>(current / d);
      remainder = current % d;
    }
    if (modulo) {
      *this = Int(static_cast<int64_t>(remainder));
      return;
    }
    Trim(mag);
    if (RepPtr()->v.FitsI64()) {
      int64_t value = RepPtr()->v.ToI64();
      if (FitsSmall(value)) *this = Int(value);
    }
  }
  friend Int operator~(const Int& a) {
    if (a.Small()) return Int(~a.Sv());
    return Int(~a.RepPtr()->v);
  }

  // ---- powers and number theory
  static Int Pow(const Int& a, const Int& e) {  // e >= 0
    if (e.Sign() < 0) PyRaise("ValueError: negative exponent");
    BigInt t1, t2;
    if (a.Small() && (a.Sv() == 0 || a.Sv() == 1))
      return e.IsZero() ? Int(1) : a;
    if (!e.Small()) PyRaise("OverflowError: exponent too large");
    return Int(BigInt::Pow(a.Big(t1), e.Big(t2)));
  }
  static Int PowMod(const Int& a, const Int& e, const Int& m) {
    // For a positive modulus fitting 63 bits and a nonnegative 64-bit exponent,
    // compute with 128-bit products (without creating a BigInt)
    if (m.FitsI64() && m.Sign() > 0 && e.FitsI64() && e.Sign() >= 0) {
      const uint64_t mod = static_cast<uint64_t>(m.ToI64());
      uint64_t base =
          static_cast<uint64_t>((a % m).ToI64());  // 0 <= base < mod
      uint64_t exp = static_cast<uint64_t>(e.ToI64());
      if (mod & 1) {  // odd modulus: Montgomery multiplication (avoids 128-bit
                      // remainders)
        uint64_t inv =
            mod;  // mod^-1 mod 2^64 (double the bit count by Newton iteration)
        for (int i = 0; i < 6; i++) inv *= 2 - mod * inv;
        const uint64_t ninv = 0 - inv;  // -mod^-1 mod 2^64
        auto redc = [&](unsigned __int128 t) -> uint64_t {
          const uint64_t mm = static_cast<uint64_t>(t) * ninv;
          uint64_t u = static_cast<uint64_t>(
              (t + static_cast<unsigned __int128>(mm) * mod) >> 64);
          return u >= mod ? u - mod : u;
        };
        uint64_t bm =
            static_cast<uint64_t>((static_cast<unsigned __int128>(base) << 64) %
                                  mod);  // base * R mod mod
        uint64_t rm = static_cast<uint64_t>(
            (static_cast<unsigned __int128>(1) << 64) % mod);  // 1 * R mod mod
        while (exp) {
          if (exp & 1) rm = redc(static_cast<unsigned __int128>(rm) * bm);
          exp >>= 1;
          if (exp) bm = redc(static_cast<unsigned __int128>(bm) * bm);
        }
        return Int(static_cast<int64_t>(redc(rm)));
      }
      uint64_t result = 1 % mod;
      while (exp) {
        if (exp & 1)
          result = static_cast<uint64_t>(
              static_cast<unsigned __int128>(result) * base % mod);
        exp >>= 1;
        if (exp)
          base = static_cast<uint64_t>(static_cast<unsigned __int128>(base) *
                                       base % mod);
      }
      return Int(static_cast<int64_t>(result));
    }
    BigInt t1, t2, t3;
    return Int(BigInt::PowMod(a.Big(t1), e.Big(t2), m.Big(t3)));
  }
  static Int Gcd(const Int& a, const Int& b) {
    // If it fits in 64 bits, use binary Euclid (without creating a BigInt)
    if (a.FitsI64() && b.FitsI64()) {
      const int64_t x = a.ToI64(), y = b.ToI64();
      uint64_t u = x < 0 ? (uint64_t(0) - static_cast<uint64_t>(x))
                         : static_cast<uint64_t>(x);
      uint64_t v = y < 0 ? (uint64_t(0) - static_cast<uint64_t>(y))
                         : static_cast<uint64_t>(y);
      if (u == 0) return FromU64Value(v);
      if (v == 0) return FromU64Value(u);
      const int shift = __builtin_ctzll(u | v);
      u >>= __builtin_ctzll(u);
      while (v != 0) {
        v >>= __builtin_ctzll(v);
        if (u > v) std::swap(u, v);
        v -= u;
      }
      return FromU64Value(u << shift);
    }
    BigInt t1, t2;
    return Int(BigInt::Gcd(a.Big(t1), b.Big(t2)));
  }
  static Int FromU64Value(uint64_t m) {
    return From128(static_cast<__int128>(m));
  }
  static Int Isqrt(const Int& a) {
    BigInt t;
    return Int(BigInt::Isqrt(a.Big(t)));
  }

  // ---- conversions
  std::string ToString(int base = 10) const {
    if (Small() && base == 10) return std::to_string(Sv());
    BigInt t;
    return Big(t).ToString(base);
  }
  static Int FromString(std::string_view s, int base = 10) {
    return Int(BigInt::FromString(s, base));
  }
  int64_t Hash() const {
    if (Small()) {
      int64_t v = Sv();
      const int64_t P = (int64_t(1) << 61) - 1;
      if (v > -P && v < P) return v == -1 ? -2 : v;
    }
    BigInt t;
    return Big(t).Hash();
  }
  double ToDouble() const {
    if (Small()) return static_cast<double>(Sv());
    return RepPtr()->v.ToDouble();
  }
  static Int FromDouble(double d) { return Int(BigInt::FromDouble(d)); }
  // (x >> k) & 1, with k >= 0
  Int BitAt(const Int& k) const {
    if (k.Sign() < 0) PyRaise("ValueError: negative shift count");
    if (!k.Small() || k.Sv() >= (int64_t(1) << 62))
      return Int(Sign() < 0 ? 1 : 0);  // huge shift: only the sign remains
    const uint64_t c = static_cast<uint64_t>(k.Sv());
    if (Small())
      return Int(static_cast<int64_t>((Sv() >> (c > 63 ? 63 : c)) & 1));
    return Int(static_cast<int64_t>(RepPtr()->v.BitAt(c)));
  }
  size_t BitLength() const {
    if (Small()) {
      int64_t v = Sv();
      uint64_t m = v < 0 ? static_cast<uint64_t>(-v) : static_cast<uint64_t>(v);
      return m ? 64 - __builtin_clzll(m) : 0;
    }
    return RepPtr()->v.BitLength();
  }
  size_t BitCount() const {
    if (Small()) {
      int64_t v = Sv();
      return __builtin_popcountll(v < 0 ? static_cast<uint64_t>(-v)
                                        : static_cast<uint64_t>(v));
    }
    return RepPtr()->v.BitCount();
  }
  // Conversion to int64_t (out of range raises std::overflow_error; used for
  // indices, range, etc.)
  int64_t CheckedI64() const {
    if (Small()) return Sv();
    if (RepPtr()->v.FitsI64()) return RepPtr()->v.ToI64();
    PyRaise("OverflowError: Python int too large to convert to C long");
  }

 private:
  static Int AddSlow(const Int& a, const Int& b) {
    __int128 x, y, r;
    if (a.Get128(x) && b.Get128(y) && !__builtin_add_overflow(x, y, &r))
      return From128(r);
    BigInt t1, t2;
    return Int(a.Big(t1) + b.Big(t2));
  }
  static Int SubSlow(const Int& a, const Int& b) {
    __int128 x, y, r;
    if (a.Get128(x) && b.Get128(y) && !__builtin_sub_overflow(x, y, &r))
      return From128(r);
    BigInt t1, t2;
    return Int(a.Big(t1) - b.Big(t2));
  }
  static Int MulSlow(const Int& a, const Int& b) {
    __int128 x, y, r;
    if (a.Get128(x) && b.Get128(y) && !__builtin_mul_overflow(x, y, &r))
      return From128(r);
    BigInt t1, t2;
    return Int(a.Big(t1) * b.Big(t2));
  }
};

}  // namespace big

using Int = big::Int;
#endif  // COMPETITIVE_TRANSPILER_INT_PROMOTE

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_BIGINT_H_
