// Arbitrary-precision integers (used only with --int-overflow=promote).
//   BigInt: sign and magnitude (base 2^32 limbs), with Python int semantics
//   (floor division, two's-complement bit operations, CPython-compatible hash).
//   Int: a one-word value representing a Python int. The low bit is 1 for a
//   63-bit small integer, or 0 for a pointer to a reference-counted BigInt.
// Verified by standalone differential tests against Python int. When generated
// code defines COMPETITIVE_TRANSPILER_INT_PROMOTE, Int becomes this class.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_00B_BIGINT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_00B_BIGINT_H_
#include "00_prelude.h"

namespace pyrt {

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
namespace big {

using u32 = uint32_t;
using u64 = uint64_t;
using i64 = int64_t;
using u128 = unsigned __int128;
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

using Mag = std::vector<u32>;  // Magnitude. Least-significant limb first; no
                               // high zero limbs. Zero is empty.

constexpr size_t KARATSUBA_THRESHOLD = 32;

// ------------------------------------------------------------------
// Magnitude (unsigned) operations
inline void trim(Mag& a) {
  while (!a.empty() && a.back() == 0) a.pop_back();
}

inline int cmp_mag(const Mag& a, const Mag& b) {
  if (a.size() != b.size()) return a.size() < b.size() ? -1 : 1;
  for (size_t i = a.size(); i-- > 0;)
    if (a[i] != b[i]) return a[i] < b[i] ? -1 : 1;
  return 0;
}

inline Mag add_mag(const Mag& a, const Mag& b) {
  const Mag& x = a.size() >= b.size() ? a : b;
  const Mag& y = a.size() >= b.size() ? b : a;
  Mag r(x.size() + 1);
  u64 c = 0;
  for (size_t i = 0; i < x.size(); i++) {
    c += static_cast<u64>(x[i]) + (i < y.size() ? y[i] : 0);
    r[i] = static_cast<u32>(c);
    c >>= 32;
  }
  r[x.size()] = static_cast<u32>(c);
  trim(r);
  return r;
}

inline Mag sub_mag(const Mag& a, const Mag& b) {  // a >= b
  Mag r(a.size());
  i64 borrow = 0;
  for (size_t i = 0; i < a.size(); i++) {
    i64 d = static_cast<i64>(a[i]) - (i < b.size() ? b[i] : 0) - borrow;
    borrow = d < 0;
    r[i] = static_cast<u32>(d);
  }
  trim(r);
  return r;
}

inline Mag mul_school(const u32* a, size_t na, const u32* b, size_t nb) {
  Mag r(na + nb, 0);
  for (size_t i = 0; i < na; i++) {
    u64 c = 0;
    const u64 ai = a[i];
    for (size_t j = 0; j < nb; j++) {
      c += ai * b[j] + r[i + j];
      r[i + j] = static_cast<u32>(c);
      c >>= 32;
    }
    r[i + nb] = static_cast<u32>(c);
  }
  trim(r);
  return r;
}

inline Mag shl_limbs(const Mag& a, size_t k) {
  if (a.empty()) return a;
  Mag r(k, 0);
  r.insert(r.end(), a.begin(), a.end());
  return r;
}

inline Mag mul_mag(const Mag& a, const Mag& b);

// ------------------------------------------------------------------
// Multiplication of large numbers (NTT). Split limbs into 16-bit pieces and
// convolve with NTTs modulo two primes (998244353 and 469762049), then
// reconstruct with CRT. Each convolution term is below 2^32 * (number of terms)
// and fits the product of the two primes (about 2^58.7) when there are at most
// 2^26 terms).
constexpr size_t NTT_THRESHOLD =
    500;  // use NTT when the shorter operand has at least this many limbs

#if defined(__x86_64__) && defined(__GNUC__) && !defined(__clang__)
#define COMPETITIVE_TRANSPILER_NTT_AVX2 1
struct NttCpu {
  static bool avx2() {
    static const bool v =
        __builtin_cpu_supports("avx2");  // use only when the CPU supports AVX2
    return v;
  }
};
#endif

template <u32 P, u32 G>
struct NttMod {
  static u32 mul(u32 a, u32 b) {
    return static_cast<u32>(static_cast<u64>(a) * b % P);
  }
  static u32 power(u32 a, u64 e) {
    u32 r = 1;
    while (e) {
      if (e & 1) r = mul(r, a);
      a = mul(a, a);
      e >>= 1;
    }
    return r;
  }
  struct Tables {
    std::vector<u32> roots, shoup;
  };
  // Tables for transforms of size n (a power of two); built once and reused
  static const Tables& tables(size_t n, bool inv) {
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
        u32 root = power(G, (P - 1) / len);
        if (inv) root = power(root, P - 2);
        t->roots[half] = 1;
        for (size_t k = 1; k < half; k++)
          t->roots[half + k] = mul(t->roots[half + k - 1], root);
        for (size_t k = 0; k < half; k++)
          t->shoup[half + k] = static_cast<u32>(
              (static_cast<u64>(t->roots[half + k]) << 32) / P);
      }
      c[lg] = std::move(t);
    }
    return *c[lg];
  }
  // Forward (inv false): convert frequency order to bit-reversed order
  // DIF (no permutation). Inverse (inv true): DIT restoring bit-reversed order
  // (without 1/N scaling). Using both in this order requires no permutation
  // (pointwise products are order-independent). a.size() is a power of two
  static void transform(std::vector<u32>& a, bool inv) {
    const size_t n = a.size();
    if (n < 2) return;
    const Tables& tb = tables(n, inv);
    u32* data = a.data();
#if defined(COMPETITIVE_TRANSPILER_NTT_AVX2)
    if (n >= 16 && NttCpu::avx2()) {
      if (!inv)
        forward_avx2(data, n, tb);
      else
        inverse_avx2(data, n, tb);
      return;
    }
#endif
    if (!inv)
      forward_scalar(data, n, tb);
    else
      inverse_scalar(data, n, tb);
  }

  // Shoup's method: t * w mod P with fixed w (result 0 <= v < 2P; w_shoup =
  // floor(w * 2^32 / P)）
  static u32 shoup(u32 t, u32 w, u32 ws) {
    return t * w - static_cast<u32>((static_cast<u64>(t) * ws) >> 32) * P;
  }
  static u32 red(u32 x) {
    return std::min(x, x - P);
  }  // reduce x < 2P to 0..P-1 without a branch

  static void forward_scalar(u32* a, size_t n, const Tables& tb) {
    for (size_t len = n; len >= 2; len >>= 1) {
      const size_t half = len / 2;
      const u32* w = tb.roots.data() + half;
      const u32* ws = tb.shoup.data() + half;
      for (size_t i = 0; i < n; i += len) {
        u32* lo = a + i;
        u32* hi = lo + half;
        for (size_t k = 0; k < half; k++) {
          const u32 u = lo[k], v = hi[k];
          lo[k] = red(u + v);
          hi[k] = red(shoup(u + P - v, w[k], ws[k]));
        }
      }
    }
  }
  static void inverse_scalar(u32* a, size_t n, const Tables& tb) {
    for (size_t len = 2; len <= n; len <<= 1) {
      const size_t half = len / 2;
      const u32* w = tb.roots.data() + half;
      const u32* ws = tb.shoup.data() + half;
      for (size_t i = 0; i < n; i += len) {
        u32* lo = a + i;
        u32* hi = lo + half;
        for (size_t k = 0; k < half; k++) {
          const u32 u = lo[k];
          const u32 t = red(shoup(hi[k], w[k], ws[k]));
          lo[k] = red(u + t);
          hi[k] = red(u + P - t);
        }
      }
    }
  }
#if defined(COMPETITIVE_TRANSPILER_NTT_AVX2)
  // Eight elements at a time; stages with half < 8 are scalar
  __attribute__((target("avx2"))) static __m256i shoup8(__m256i t, __m256i w,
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
  __attribute__((target("avx2"))) static __m256i red8(__m256i x) {
    const __m256i p = _mm256_set1_epi32(static_cast<int>(P));
    return _mm256_min_epu32(x, _mm256_sub_epi32(x, p));
  }
  // Process one stage (count blocks of length len from a) with AVX2 (half
  // < 8 uses the scalar path)
  __attribute__((target("avx2"))) static void stage_fwd(u32* a, size_t len,
                                                        size_t count,
                                                        const Tables& tb) {
    const __m256i p = _mm256_set1_epi32(static_cast<int>(P));
    const size_t half = len / 2;
    const u32* w = tb.roots.data() + half;
    const u32* ws = tb.shoup.data() + half;
    for (size_t blk = 0; blk < count; blk++) {
      u32* lo = a + blk * len;
      u32* hi = lo + half;
      if (half < 8) {
        for (size_t k = 0; k < half; k++) {
          const u32 u = lo[k], v = hi[k];
          lo[k] = red(u + v);
          hi[k] = red(shoup(u + P - v, w[k], ws[k]));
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
        __m256i sum = red8(_mm256_add_epi32(u, v));
        __m256i d = _mm256_sub_epi32(_mm256_add_epi32(u, p), v);
        _mm256_storeu_si256(reinterpret_cast<__m256i*>(lo + k), sum);
        _mm256_storeu_si256(reinterpret_cast<__m256i*>(hi + k),
                            red8(shoup8(d, wk, wsk)));
      }
    }
  }
  __attribute__((target("avx2"))) static void stage_inv(u32* a, size_t len,
                                                        size_t count,
                                                        const Tables& tb) {
    const __m256i p = _mm256_set1_epi32(static_cast<int>(P));
    const size_t half = len / 2;
    const u32* w = tb.roots.data() + half;
    const u32* ws = tb.shoup.data() + half;
    for (size_t blk = 0; blk < count; blk++) {
      u32* lo = a + blk * len;
      u32* hi = lo + half;
      if (half < 8) {
        for (size_t k = 0; k < half; k++) {
          const u32 u = lo[k];
          const u32 t = red(shoup(hi[k], w[k], ws[k]));
          lo[k] = red(u + t);
          hi[k] = red(u + P - t);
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
        __m256i t = red8(shoup8(h, wk, wsk));
        _mm256_storeu_si256(reinterpret_cast<__m256i*>(lo + k),
                            red8(_mm256_add_epi32(u, t)));
        _mm256_storeu_si256(reinterpret_cast<__m256i*>(hi + k),
                            red8(_mm256_sub_epi32(_mm256_add_epi32(u, p), t)));
      }
    }
  }
  // For stages too large for cache (len > 4096), make one
  // pass over everything, then recurse on halves (avoid reading/writing
  // everything per stage)
  static constexpr size_t BLOCK = 4096;
  __attribute__((target("avx2"))) static void forward_rec(u32* a, size_t len,
                                                          const Tables& tb) {
    if (len <= BLOCK) {
      for (size_t l = len; l >= 2; l >>= 1) stage_fwd(a, l, len / l, tb);
      return;
    }
    stage_fwd(a, len, 1, tb);
    forward_rec(a, len / 2, tb);
    forward_rec(a + len / 2, len / 2, tb);
  }
  __attribute__((target("avx2"))) static void inverse_rec(u32* a, size_t len,
                                                          const Tables& tb) {
    if (len <= BLOCK) {
      for (size_t l = 2; l <= len; l <<= 1) stage_inv(a, l, len / l, tb);
      return;
    }
    inverse_rec(a, len / 2, tb);
    inverse_rec(a + len / 2, len / 2, tb);
    stage_inv(a, len, 1, tb);
  }
  __attribute__((target("avx2"))) static void forward_avx2(u32* a, size_t n,
                                                           const Tables& tb) {
    forward_rec(a, n, tb);
  }
  __attribute__((target("avx2"))) static void inverse_avx2(u32* a, size_t n,
                                                           const Tables& tb) {
    inverse_rec(a, n, tb);
  }
#endif
};

// Build the NTT input (16-bit coefficients) of length n and apply forward
// transforms for the two primes. When multiplying the same number repeatedly,
// transform only once.
struct NttOperand {
  size_t n = 0;
  std::vector<u32> f1, f2;
};

inline void ntt_prepare(NttOperand& o, const Mag& x, size_t n) {
  using M1 = NttMod<998244353, 3>;
  using M2 = NttMod<469762049, 3>;
  o.n = n;
  o.f1.assign(n, 0);
  for (size_t i = 0; i < x.size(); i++) {
    o.f1[2 * i] = x[i] & 0xffff;
    o.f1[2 * i + 1] = x[i] >> 16;
  }
  o.f2 = o.f1;
  M1::transform(o.f1, false);
  M2::transform(o.f2, false);
}

inline size_t ntt_size_for(size_t limbs_a, size_t limbs_b) {
  size_t n = 1;
  while (n < (limbs_a + limbs_b) * 2) n <<= 1;
  return n;
}

// a * b. If bt is non-null, use the precomputed transform of b (when bt->n
// is sufficient for the product).
inline Mag mul_ntt_impl(const Mag& a, const Mag& b, const NttOperand* bt) {
  using M1 = NttMod<998244353, 3>;
  using M2 = NttMod<469762049, 3>;
  const u32 P1 = 998244353, P2 = 469762049;
  const size_t na = a.size() * 2,
               nb = b.size() * 2;  // number of 16-bit coefficients
  const size_t n =
      (bt && bt->n >= na + nb) ? bt->n : ntt_size_for(a.size(), b.size());
  if (bt && bt->n != n) bt = nullptr;
  std::vector<u32> a1(n, 0);
  for (size_t i = 0; i < a.size(); i++) {
    a1[2 * i] = a[i] & 0xffff;
    a1[2 * i + 1] = a[i] >> 16;
  }
  std::vector<u32> a2 = a1;
  M1::transform(a1, false);
  M2::transform(a2, false);
  NttOperand tmp;
  if (!bt) {
    ntt_prepare(tmp, b, n);
    bt = &tmp;
  }
  for (size_t i = 0; i < n; i++) {
    a1[i] = M1::mul(a1[i], bt->f1[i]);
    a2[i] = M2::mul(a2[i], bt->f2[i]);
  }
  M1::transform(a1, true);
  M2::transform(a2, true);
  const u32 inv1 = M1::power(static_cast<u32>(n % P1), P1 - 2),
            inv2 = M2::power(static_cast<u32>(n % P2), P2 - 2);
  const u32 p1_inv_p2 = M2::power(P1 % P2, P2 - 2);
  // Combine 1/n with the CRT coefficient: x = x1 + P1 * ((x2 - x1) * P1^-1
  // mod P2)
  Mag r(a.size() + b.size() + 1, 0);
  u64 carry = 0;
  size_t out = 0;  // output position in 16-bit units
  for (size_t i = 0; i < na + nb; i++) {
    const u32 x1 = M1::mul(a1[i], inv1), x2 = M2::mul(a2[i], inv2);
    const u32 d = x2 + P2 - x1 % P2;  // x2 - (x1 mod P2) + P2。0 < d < 2 * P2
    const u32 dm = d >= P2 ? d - P2 : d;
    u32 t = M2::mul(dm, p1_inv_p2);
    const u64 x = x1 + static_cast<u64>(P1) * t;  // 0 <= x < P1 * P2
    carry += x;
    const u32 piece = static_cast<u32>(carry & 0xffff);
    carry >>= 16;
    r[out / 2] |= (out % 2) ? (piece << 16) : piece;
    out++;
  }
  while (carry) {
    r[out / 2] |= (out % 2) ? (static_cast<u32>(carry & 0xffff) << 16)
                            : static_cast<u32>(carry & 0xffff);
    carry >>= 16;
    out++;
  }
  trim(r);
  return r;
}
inline Mag mul_ntt(const Mag& a, const Mag& b) {
  return mul_ntt_impl(a, b, nullptr);
}

inline Mag slice_mag(const Mag& a, size_t lo, size_t hi) {  // limb [lo, hi)
  if (lo >= a.size()) return Mag();
  Mag r(a.begin() + lo, a.begin() + std::min(hi, a.size()));
  trim(r);
  return r;
}

inline Mag mul_mag(const Mag& a, const Mag& b) {
  if (a.empty() || b.empty()) return Mag();
  const size_t na = a.size(), nb = b.size();
  if (std::min(na, nb) < KARATSUBA_THRESHOLD)
    return mul_school(a.data(), na, b.data(), nb);
  if (std::min(na, nb) >= NTT_THRESHOLD) return mul_ntt(a, b);
  const size_t h = std::max(na, nb) / 2;
  if (std::min(na, nb) <= h) {  // Very different lengths: split the longer side
                                // by the shorter length
    const Mag& big = na >= nb ? a : b;
    const Mag& small = na >= nb ? b : a;
    Mag r;
    for (size_t lo = 0; lo < big.size(); lo += small.size()) {
      Mag part = mul_mag(slice_mag(big, lo, lo + small.size()), small);
      r = add_mag(r, shl_limbs(part, lo));
    }
    return r;
  }
  Mag a0 = slice_mag(a, 0, h), a1 = slice_mag(a, h, a.size());
  Mag b0 = slice_mag(b, 0, h), b1 = slice_mag(b, h, b.size());
  Mag z0 = mul_mag(a0, b0);
  Mag z2 = mul_mag(a1, b1);
  Mag z1 = sub_mag(sub_mag(mul_mag(add_mag(a0, a1), add_mag(b0, b1)), z0), z2);
  return add_mag(add_mag(shl_limbs(z2, 2 * h), shl_limbs(z1, h)), z0);
}

inline void divmod_small(const Mag& a, u32 d, Mag& q, u32& r) {
  q.assign(a.size(), 0);
  u64 rem = 0;
  for (size_t i = a.size(); i-- > 0;) {
    u64 cur = (rem << 32) | a[i];
    q[i] = static_cast<u32>(cur / d);
    rem = cur % d;
  }
  trim(q);
  r = static_cast<u32>(rem);
}

inline Mag shl_bits_mag(const Mag& a, unsigned s,
                        size_t extra) {  // 0 <= s < 32; append extra high limbs
  Mag r(a.size() + extra, 0);
  if (s == 0) {
    std::copy(a.begin(), a.end(), r.begin());
    return r;
  }
  u32 carry = 0;
  for (size_t i = 0; i < a.size(); i++) {
    r[i] = (a[i] << s) | carry;
    carry = a[i] >> (32 - s);
  }
  if (extra) r[a.size()] = carry;
  return r;
}

// Knuth's algorithm D (Hacker's Delight form). b is nonzero
inline void divmod_knuth(const Mag& a, const Mag& b, Mag& q, Mag& r) {
  if (cmp_mag(a, b) < 0) {
    q.clear();
    r = a;
    return;
  }
  if (b.size() == 1) {
    u32 rr;
    divmod_small(a, b[0], q, rr);
    r.clear();
    if (rr) r.push_back(rr);
    return;
  }
  const unsigned s = __builtin_clz(b.back());
  Mag v = shl_bits_mag(b, s, 0);
  Mag u = shl_bits_mag(a, s, 1);
  const size_t n = v.size(), m = a.size() - n;
  q.assign(m + 1, 0);
  const u64 BASE = u64(1) << 32;
  for (size_t jj = m + 1; jj-- > 0;) {
    const size_t j = jj;
    u64 num = (static_cast<u64>(u[j + n]) << 32) | u[j + n - 1];
    u64 qhat = num / v[n - 1];
    u64 rhat = num - qhat * v[n - 1];
    while (qhat >= BASE || qhat * v[n - 2] > ((rhat << 32) | u[j + n - 2])) {
      qhat--;
      rhat += v[n - 1];
      if (rhat >= BASE) break;
    }
    i64 borrow = 0;
    u64 carry = 0;
    for (size_t i = 0; i < n; i++) {
      u64 p = qhat * v[i] + carry;
      carry = p >> 32;
      i64 t = static_cast<i64>(u[i + j]) - borrow -
              static_cast<i64>(p & 0xffffffffu);
      u[i + j] = static_cast<u32>(t);
      borrow = t < 0;
    }
    i64 t = static_cast<i64>(u[j + n]) - borrow - static_cast<i64>(carry);
    u[j + n] = static_cast<u32>(t);
    q[j] = static_cast<u32>(qhat);
    if (t < 0) {  // subtracted too much: add one back
      q[j]--;
      u64 c = 0;
      for (size_t i = 0; i < n; i++) {
        c += static_cast<u64>(u[i + j]) + v[i];
        u[i + j] = static_cast<u32>(c);
        c >>= 32;
      }
      u[j + n] += static_cast<u32>(c);
    }
  }
  trim(q);
  r.assign(n, 0);
  if (s == 0) {
    for (size_t i = 0; i < n; i++) r[i] = u[i];
  } else {
    for (size_t i = 0; i < n; i++)
      r[i] = (u[i] >> s) | (static_cast<u32>(u[i + 1]) << (32 - s));
  }
  trim(r);
}

inline size_t bit_length_mag(const Mag& a) {
  if (a.empty()) return 0;
  return a.size() * 32 - __builtin_clz(a.back());
}

inline Mag shl_mag(const Mag& a, u64 n) {
  if (a.empty() || n == 0) return a;
  size_t limbs = n / 32;
  unsigned bits = n % 32;
  Mag r = shl_bits_mag(a, bits, 1);
  trim(r);
  return shl_limbs(r, limbs);
}

inline Mag shr_mag(const Mag& a, u64 n) {  // truncating
  size_t limbs = n / 32;
  unsigned bits = n % 32;
  if (limbs >= a.size()) return Mag();
  Mag r(a.size() - limbs);
  for (size_t i = 0; i < r.size(); i++) {
    u64 lo = a[i + limbs];
    u64 hi = (i + limbs + 1 < a.size()) ? a[i + limbs + 1] : 0;
    r[i] = static_cast<u32>(((hi << 32) | lo) >> bits);
  }
  trim(r);
  return r;
}

// ------------------------------------------------------------------
// Division of large numbers (Newton iteration). Compute X ≈ B^(2k) / b (B =
// 2^32) by Newton iteration and estimate the quotient with multiplication
// alone. The error is a few units; finally compute the exact remainder and
// correct. Used only for large divisors and quotients (otherwise algorithm
// D）。
constexpr size_t NEWTON_DIV_THRESHOLD =
    4000;  // divisor limb count must be at least this
constexpr size_t NEWTON_DIV_THRESHOLD_CACHED =
    1000;  // minimum divisor limbs when a reusable reciprocal context exists
constexpr size_t NEWTON_QUOT_MIN =
    64;  // quotient limb count must be at least this

inline Mag shr_limbs(const Mag& a, size_t k) {
  return k >= a.size()
             ? Mag()
             : Mag(a.begin() + static_cast<std::ptrdiff_t>(k), a.end());
}
inline Mag pow_limbs(size_t k) {
  Mag r(k + 1, 0);
  r[k] = 1;
  return r;
}  // B^k

// b has exactly k limbs with the top bit set. The result approximates B^(2k) /
// b (k + 1 limbs, error a few units).
inline Mag recip_mag(const Mag& b) {
  const size_t k = b.size();
  if (k <= 32) {
    Mag q, r;
    divmod_knuth(pow_limbs(2 * k), b, q, r);
    return q;
  }
  const size_t h = k / 2 + 1;
  Mag xh = recip_mag(shr_limbs(b, k - h));  // reciprocal of the top h limbs
  Mag x0 = shl_limbs(xh, k - h);
  Mag t = mul_mag(b, x0);  // ≈ B^(2k)
  const Mag one = pow_limbs(2 * k);
  Mag x1;
  if (cmp_mag(t, one) <= 0) {
    Mag e = sub_mag(one, t);
    trim(e);
    Mag d = shr_limbs(mul_mag(x0, e), 2 * k);
    x1 = add_mag(x0, d);
  } else {
    Mag e = sub_mag(t, one);
    trim(e);
    Mag d = add_mag(shr_limbs(mul_mag(x0, e), 2 * k), Mag{1});
    trim(d);
    x1 = cmp_mag(x0, d) > 0 ? sub_mag(x0, d) : Mag();
  }
  trim(x1);
  return x1;
}

// When dividing repeatedly by the same divisor (decimal conversion), compute
// normalization and the reciprocal once.
struct NewtonDivisor {
  Mag b;        // divisor
  unsigned sh;  // left shift to set the top bit
  Mag bn;       // normalized divisor (b << sh)
  Mag x;        // reciprocal of bn (B^(2nb) / bn)
  // NTT transforms of the multiplicands x and bn (built on first use)
  mutable NttOperand xt, bt;
  mutable bool prepared = false;
};
inline void make_newton_divisor(NewtonDivisor& d, const Mag& b) {
  d.b = b;
  d.sh = __builtin_clz(b.back());
  d.bn = shl_bits_mag(b, d.sh, 0);
  d.x = recip_mag(d.bn);
}

// a.size() <= 2 * b.size() - 1, b.size() >= 2, quotient at least 2 limbs.
// Shift both left so the top bit is set. When cd
// exists and the quotient is long enough (the reciprocal covers the whole
// divisor), use cd normalization and reciprocal.
inline void divmod_newton_core(const Mag& a, const Mag& b, Mag& q, Mag& r,
                               const NewtonDivisor* cd = nullptr) {
  const size_t nb = b.size();
  const unsigned sh = cd ? cd->sh : __builtin_clz(b.back());
  Mag bn_local;
  if (!cd) bn_local = shl_bits_mag(b, sh, 0);
  const Mag& bn = cd ? cd->bn : bn_local;
  Mag an = shl_bits_mag(a, sh, 1);
  trim(an);
  const size_t p = an.size() - nb + 1;  // quotient limb count (upper bound)
  const size_t k = std::min(nb, p + 2);
  const size_t drop = nb - k;
  Mag x_local;
  if (!(cd && k == nb)) x_local = recip_mag(shr_limbs(bn, drop));
  const Mag& x = (cd && k == nb) ? cd->x : x_local;
  const Mag ah = shr_limbs(an, drop);
  const bool use_cache = cd && k == nb && nb >= NTT_THRESHOLD;
  if (use_cache && !cd->prepared) {
    // Transform the multiplicand to hold q0 (at most p limbs) times ah (at most
    // 2 * nb limbs).
    ntt_prepare(cd->xt, cd->x, ntt_size_for(2 * nb + 2, nb + 1));
    ntt_prepare(cd->bt, cd->bn, ntt_size_for(nb + 2, nb));
    cd->prepared = true;
  }
  Mag q0 = shr_limbs(use_cache ? mul_ntt_impl(ah, x, &cd->xt) : mul_mag(ah, x),
                     2 * k);
  trim(q0);
  // Correct using the exact remainder
  Mag t = use_cache ? mul_ntt_impl(q0, bn, &cd->bt) : mul_mag(q0, bn);
  trim(t);
  int guard = 0;
  while (cmp_mag(t, an) > 0) {  // quotient too large
    q0 = sub_mag(q0, Mag{1});
    trim(q0);
    t = sub_mag(t, bn);
    trim(t);
    if (++guard > 64) {
      divmod_knuth(a, b, q, r);
      return;
    }
  }
  Mag rem = sub_mag(an, t);
  trim(rem);
  while (cmp_mag(rem, bn) >= 0) {  // quotient too small
    q0 = add_mag(q0, Mag{1});
    trim(q0);
    rem = sub_mag(rem, bn);
    trim(rem);
    if (++guard > 64) {
      divmod_knuth(a, b, q, r);
      return;
    }
  }
  q = std::move(q0);
  // Shift the remainder right by sh
  r.assign(rem.size(), 0);
  for (size_t i = 0; i < rem.size(); i++) {
    u64 cur =
        rem[i] | (i + 1 < rem.size() ? static_cast<u64>(rem[i + 1]) << 32 : 0);
    r[i] = static_cast<u32>(cur >> sh);
  }
  trim(r);
}

inline void divmod_mag(const Mag& a, const Mag& b, Mag& q, Mag& r,
                       const NewtonDivisor* cd = nullptr) {
  const size_t nb = b.size(), na = a.size();
  if (nb < (cd ? NEWTON_DIV_THRESHOLD_CACHED : NEWTON_DIV_THRESHOLD) ||
      na < nb + NEWTON_QUOT_MIN || cmp_mag(a, b) < 0) {
    divmod_knuth(a, b, q, r);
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
    Mag cur = shl_limbs(rem, take);
    if (cur.size() < take) cur.resize(take, 0);
    for (size_t i = 0; i < take; i++) cur[i] = a[pos + i];
    trim(cur);
    Mag qp;
    if (cmp_mag(cur, b) < 0) {
      rem = std::move(cur);
    } else if (cur.size() < nb + 2 || cur.size() - nb + 1 < 2) {
      divmod_knuth(cur, b, qp, rem);
    } else {
      divmod_newton_core(cur, b, qp, rem, cd);
    }
    for (size_t i = 0; i < qp.size(); i++) q[pos + i] = qp[i];
  }
  trim(q);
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
  const NewtonDivisor* divisor(size_t j) {
    if (get(j).size() < NEWTON_DIV_THRESHOLD_CACHED) return nullptr;
    while (dv.size() <= j) dv.emplace_back();
    if (!dv[j]) {
      dv[j].reset(new NewtonDivisor());
      make_newton_divisor(*dv[j], get(j));
    }
    return dv[j].get();
  }
  const Mag& get(size_t j) {
    while (p.size() <= j) {
      if (p.empty()) {
        Mag r{1}, b{static_cast<u32>(base)};
        for (size_t e = T; e; e >>= 1) {
          if (e & 1) r = mul_mag(r, b);
          if (e > 1) b = mul_mag(b, b);
        }
        p.push_back(std::move(r));
      } else {
        p.push_back(mul_mag(p.back(), p.back()));
      }
    }
    return p[j];
  }
};

// Number of digits k fitting in one u32 (base^k <= 2^32)
inline int digits_per_limb(int base) {
  u64 c = base;
  int k = 1;
  while (c * base <= 0xffffffffull) {
    c *= base;
    k++;
  }
  return k;
}

// Convert digits d[0..n) (values 0..base-1) to Mag naively when n is small
inline Mag small_digits_to_mag(const unsigned char* d, size_t n, int base) {
  const int k = digits_per_limb(base);
  Mag r;
  size_t i = 0;
  while (i < n) {
    size_t len = (i == 0 && n % k != 0) ? n % k : static_cast<size_t>(k);
    u64 v = 0, mult = 1;
    for (size_t t = 0; t < len; t++) {
      v = v * base + d[i + t];
      mult *= base;
    }
    u64 carry = v;
    for (size_t j = 0; j < r.size(); j++) {
      carry += static_cast<u64>(r[j]) * mult;
      r[j] = static_cast<u32>(carry);
      carry >>= 32;
    }
    while (carry) {
      r.push_back(static_cast<u32>(carry));
      carry >>= 32;
    }
    i += len;
  }
  trim(r);
  return r;
}

// Split digits into halves and compute first * base^m + second, with m = T *
// 2^j (number of digits in the second half). O(M(n) log n).
inline Mag digits_to_mag(const unsigned char* d, size_t n, DigitPows& P) {
  if (n <= DigitPows::T) return small_digits_to_mag(d, n, P.base);
  size_t j = 0;
  while ((DigitPows::T << (j + 1)) < n) j++;
  const size_t m = DigitPows::T << j;
  Mag lo = digits_to_mag(d + (n - m), m, P);
  Mag hi = digits_to_mag(d, n - m, P);
  Mag r = add_mag(mul_mag(hi, P.get(j)), lo);
  trim(r);
  return r;
}

// When the base is a power of two: one digit is bits wide. Just place bits
// (O(n)).
inline Mag pow2_digits_to_mag(const unsigned char* d, size_t n, int bits) {
  Mag r((n * bits + 31) / 32 + 1, 0);
  size_t pos = 0;
  for (size_t i = n; i-- > 0; pos += bits) {
    u64 v = static_cast<u64>(d[i]) << (pos % 32);
    r[pos / 32] |= static_cast<u32>(v);
    r[pos / 32 + 1] |= static_cast<u32>(v >> 32);
  }
  trim(r);
  return r;
}

inline int pow2_bits(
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
// x < base^nd。O(M(n) log n)
inline void mag_to_digits_padded(const Mag& x, size_t nd, DigitPows& P,
                                 std::string& out) {
  static const char* digits = "0123456789abcdefghijklmnopqrstuvwxyz";
  if (nd <= DigitPows::T) {
    // Naively divide by the number of digits fitting in u32
    const int k = digits_per_limb(P.base);
    u32 chunk = 1;
    for (int i = 0; i < k; i++) chunk *= P.base;
    std::string tmp;
    tmp.reserve(nd);
    Mag cur = x;
    while (tmp.size() < nd) {
      u32 r = 0;
      if (!cur.empty()) {
        Mag q;
        divmod_small(cur, chunk, q, r);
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
  divmod_mag(x, P.get(j), q, r, P.divisor(j));
  mag_to_digits_padded(q, nd - m, P, out);
  mag_to_digits_padded(r, m, P, out);
}

// When the base is a power of two: just extract bits (O(n)).
inline std::string pow2_mag_to_string(const Mag& x, int bits) {
  static const char* digits = "0123456789abcdefghijklmnopqrstuvwxyz";
  size_t total = x.size() * 32 - (x.empty() ? 0 : __builtin_clz(x.back()));
  size_t nd = (total + bits - 1) / bits;
  std::string out;
  out.reserve(nd);
  for (size_t i = nd; i-- > 0;) {
    size_t pos = i * bits;
    u64 v = x[pos / 32] >> (pos % 32);
    if (pos % 32 + bits > 32 && pos / 32 + 1 < x.size())
      v |= static_cast<u64>(x[pos / 32 + 1]) << (32 - pos % 32);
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
  BigInt(i64 v) {  // NOLINT: allow implicit conversion
    neg = v < 0;
    u64 m = neg ? (~static_cast<u64>(v) + 1) : static_cast<u64>(v);
    while (m) {
      mag.push_back(static_cast<u32>(m));
      m >>= 32;
    }
  }
  BigInt(int v) : BigInt(static_cast<i64>(v)) {}
  static BigInt from_u64(u64 m) {
    BigInt r;
    while (m) {
      r.mag.push_back(static_cast<u32>(m));
      m >>= 32;
    }
    return r;
  }
  static BigInt make(bool neg, Mag m) {
    trim(m);
    BigInt r;
    r.neg = m.empty() ? false : neg;
    r.mag = std::move(m);
    return r;
  }

  bool is_zero() const { return mag.empty(); }
  int sign() const { return mag.empty() ? 0 : (neg ? -1 : 1); }
  bool fits_i64() const {
    if (mag.size() > 2) return false;
    u64 m = 0;
    for (size_t i = mag.size(); i-- > 0;) m = (m << 32) | mag[i];
    return neg ? m <= (u64(1) << 63) : m < (u64(1) << 63);
  }
  i64 to_i64() const {  // valid when fits_i64()
    u64 m = 0;
    for (size_t i = mag.size(); i-- > 0;) m = (m << 32) | mag[i];
    return neg ? static_cast<i64>(~m + 1) : static_cast<i64>(m);
  }
  size_t bit_length() const { return bit_length_mag(mag); }
  // (x >> k) & 1 (test bit k without allocation; negative numbers use infinite
  // two's-complement representation)
  int bit_at(u64 k) const {
    auto mag_bit = [&](u64 i) -> int {
      return i / 32 < mag.size() ? (mag[i / 32] >> (i % 32)) & 1 : 0;
    };
    if (!neg) return mag_bit(k);
    // The two's-complement bits of -m are the bits of (m - 1) inverted. m - 1
    // flips the lowest set bit of m and all lower bits.
    u64 tz = 0;
    while (tz / 32 < mag.size() && mag[tz / 32] == 0) tz += 32;
    while (!((mag[tz / 32] >> (tz % 32)) & 1)) tz++;
    int b = k < tz ? 1 : (k == tz ? 0 : mag_bit(k));
    return !b;
  }
  size_t bit_count() const {
    size_t c = 0;
    for (u32 x : mag) c += __builtin_popcount(x);
    return c;
  }

  // ---- comparison
  friend int compare(const BigInt& a, const BigInt& b) {
    if (a.neg != b.neg) return a.neg ? -1 : 1;
    int c = cmp_mag(a.mag, b.mag);
    return a.neg ? -c : c;
  }
  friend bool operator==(const BigInt& a, const BigInt& b) {
    return a.neg == b.neg && a.mag == b.mag;
  }
  friend bool operator!=(const BigInt& a, const BigInt& b) { return !(a == b); }
  friend bool operator<(const BigInt& a, const BigInt& b) {
    return compare(a, b) < 0;
  }
  friend bool operator>(const BigInt& a, const BigInt& b) {
    return compare(a, b) > 0;
  }
  friend bool operator<=(const BigInt& a, const BigInt& b) {
    return compare(a, b) <= 0;
  }
  friend bool operator>=(const BigInt& a, const BigInt& b) {
    return compare(a, b) >= 0;
  }

  // ---- arithmetic
  friend BigInt operator-(const BigInt& a) {
    BigInt r = a;
    if (!r.mag.empty()) r.neg = !r.neg;
    return r;
  }
  friend BigInt abs(const BigInt& a) {
    BigInt r = a;
    r.neg = false;
    return r;
  }
  friend BigInt operator+(const BigInt& a, const BigInt& b) {
    if (a.neg == b.neg) return make(a.neg, add_mag(a.mag, b.mag));
    int c = cmp_mag(a.mag, b.mag);
    if (c == 0) return BigInt();
    return c > 0 ? make(a.neg, sub_mag(a.mag, b.mag))
                 : make(b.neg, sub_mag(b.mag, a.mag));
  }
  friend BigInt operator-(const BigInt& a, const BigInt& b) { return a + (-b); }
  friend BigInt operator*(const BigInt& a, const BigInt& b) {
    return make(a.neg != b.neg, mul_mag(a.mag, b.mag));
  }

  // Floor division (Python //, %, divmod). b == 0 raises std::domain_error
  static void floordivmod(const BigInt& a, const BigInt& b, BigInt& q,
                          BigInt& r) {
    if (b.is_zero()) PyRaise("ZeroDivisionError");
    Mag qm, rm;
    divmod_mag(a.mag, b.mag, qm, rm);
    q = make(a.neg != b.neg, std::move(qm));  // truncation toward zero
    r = make(a.neg, std::move(rm));
    if (!r.is_zero() &&
        (r.neg != b.neg)) {  // nonzero remainder with a different sign from the
                             // divisor: adjust to floor
      q = q - BigInt(1);
      r = r + b;
    }
  }
  friend BigInt operator/(const BigInt& a, const BigInt& b) {
    BigInt q, r;
    floordivmod(a, b, q, r);
    return q;
  }
  friend BigInt operator%(const BigInt& a, const BigInt& b) {
    BigInt q, r;
    floordivmod(a, b, q, r);
    return r;
  }

  // ---- shifts (as in Python; right shift is floor)
  friend BigInt operator<<(const BigInt& a, u64 n) {
    return make(a.neg, shl_mag(a.mag, n));
  }
  friend BigInt operator>>(const BigInt& a, u64 n) {
    if (!a.neg) return make(false, shr_mag(a.mag, n));
    // Negative: -(((|a| - 1) >> n) + 1)
    Mag m1 = sub_mag(a.mag, Mag{1});
    return make(true, add_mag(shr_mag(m1, n), Mag{1}));
  }

  // ---- bit operations (infinite-width two's complement)
  static Mag twos(const BigInt& a,
                  size_t limbs) {  // sign-extended two's complement in the
                                   // given number of limbs
    Mag r(limbs, 0);
    for (size_t i = 0; i < a.mag.size() && i < limbs; i++) r[i] = a.mag[i];
    if (a.neg) {
      u64 c = 1;
      for (size_t i = 0; i < limbs; i++) {
        c += static_cast<u32>(~r[i]);
        r[i] = static_cast<u32>(c);
        c >>= 32;
      }
    }
    return r;
  }
  static BigInt from_twos(Mag r) {  // negative when the top bit is 1
    bool negv = !r.empty() && (r.back() >> 31);
    if (negv) {
      u64 c = 1;
      for (size_t i = 0; i < r.size(); i++) {
        c += static_cast<u32>(~r[i]);
        r[i] = static_cast<u32>(c);
        c >>= 32;
      }
    }
    return make(negv, std::move(r));
  }
  template <class F>
  static BigInt bitop(const BigInt& a, const BigInt& b, F f) {
    if (!a.neg && !b.neg) {  // both nonnegative: compute limb by limb directly
                             // (no two's-complement conversion needed)
      const size_t na = a.mag.size(), nb = b.mag.size(), n = std::max(na, nb);
      Mag r(n);
      for (size_t i = 0; i < n; i++)
        r[i] = f(i < na ? a.mag[i] : 0, i < nb ? b.mag[i] : 0);
      trim(r);
      return make(false, std::move(r));
    }
    size_t limbs = std::max(a.mag.size(), b.mag.size()) + 1;
    Mag x = twos(a, limbs), y = twos(b, limbs);
    for (size_t i = 0; i < limbs; i++) x[i] = f(x[i], y[i]);
    return from_twos(std::move(x));
  }
  friend BigInt operator&(const BigInt& a, const BigInt& b) {
    return bitop(a, b, [](u32 x, u32 y) { return x & y; });
  }
  friend BigInt operator|(const BigInt& a, const BigInt& b) {
    return bitop(a, b, [](u32 x, u32 y) { return x | y; });
  }
  friend BigInt operator^(const BigInt& a, const BigInt& b) {
    return bitop(a, b, [](u32 x, u32 y) { return x ^ y; });
  }
  friend BigInt operator~(const BigInt& a) { return -a - BigInt(1); }

  // ---- powers
  static BigInt pow(const BigInt& base, const BigInt& e) {  // e >= 0
    BigInt r(1), b = base;
    size_t n = e.bit_length();
    for (size_t i = 0; i < n; i++) {
      if ((e.mag[i / 32] >> (i % 32)) & 1) r = r * b;
      if (i + 1 < n) b = b * b;
    }
    return r;
  }
  static BigInt gcd(BigInt a, BigInt b) {
    a.neg = b.neg = false;
    while (!b.is_zero()) {
      BigInt t = a % b;
      a = std::move(b);
      b = std::move(t);
    }
    return a;
  }
  // Extended Euclid: inverse of a modulo |m| (a value in [0, |m|)), or
  // std::domain_error
  static BigInt modinv(const BigInt& a, const BigInt& m) {
    BigInt M = abs(m), r0 = M, r1 = a % M, s0(0), s1(1);
    while (!r1.is_zero()) {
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
  static BigInt powmod(const BigInt& base, const BigInt& e,
                       const BigInt& m) {  // pow(base, e, m)
    if (m.is_zero()) PyRaise("ValueError: pow() 3rd argument cannot be 0");
    BigInt b = base % m, ee = e;
    if (e.neg) {
      b = modinv(b, m) % m;
      ee = -e;
    }
    BigInt r = BigInt(1) % m;
    size_t n = ee.bit_length();
    for (size_t i = 0; i < n; i++) {
      if ((ee.mag[i / 32] >> (i % 32)) & 1) r = (r * b) % m;
      if (i + 1 < n) b = (b * b) % m;
    }
    return r;
  }
  static BigInt isqrt(const BigInt& a) {  // a >= 0
    if (a.is_zero()) return BigInt();
    BigInt x = BigInt(1) << ((a.bit_length() + 1) / 2);
    for (;;) {
      BigInt y = (x + a / x) >> 1;
      if (y >= x) return x;
      x = std::move(y);
    }
  }

  // ---- strings
  std::string to_string(
      int base = 10) const {  // signed digit string (no prefix)
    if (mag.empty()) return "0";
    std::string out;
    if (const int pb = pow2_bits(base)) {
      out = pow2_mag_to_string(mag, pb);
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
      mag_to_digits_padded(mag, nd, P, out);
      size_t z = 0;
      while (z + 1 < out.size() && out[z] == '0') z++;
      out.erase(0, z);
    }
    if (neg) out.insert(out.begin(), '-');
    return out;
  }
  // Python int(s, base): whitespace, sign, underscores, and prefix (when base
  // is 0 or matches). Invalid input raises std::invalid_argument
  static BigInt from_string(std::string_view s, int base = 10) {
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
    if (const int pb = pow2_bits(base)) {
      r.mag = pow2_digits_to_mag(digs.data(), digs.size(), pb);
    } else {
      DigitPows pows(base);
      r.mag = digits_to_mag(digs.data(), digs.size(), pows);
    }
    if (prev_us) bad();
    r.neg = negv && !r.mag.empty();
    return r;
  }

  // ---- hash (CPython-compatible: remainder modulo 2^61 - 1; negatives get a
  // sign; -1 is -2）
  i64 hash() const {
    const u64 P = (u64(1) << 61) - 1;
    u64 acc = 0;
    for (size_t i = 0; i < mag.size(); i++) {
      unsigned sh = (32 * i) % 61;
      u128 v = static_cast<u128>(mag[i]) << sh;
      acc = static_cast<u64>((static_cast<u128>(acc) + v) % P);
    }
    i64 h = static_cast<i64>(acc);
    if (neg) h = -h;
    if (h == -1) h = -2;
    return h;
  }

  // ---- conversion to/from float
  double to_double()
      const {  // round to nearest even; too large raises std::overflow_error
    size_t n = bit_length();
    if (n == 0) return 0.0;
    double v;
    if (n <= 64) {
      u64 m = 0;
      for (size_t i = mag.size(); i-- > 0;) m = (m << 32) | mag[i];
      v = static_cast<double>(m);
    } else {
      Mag top = shr_mag(mag, n - 64);
      u64 m = (static_cast<u64>(top.size() > 1 ? top[1] : 0) << 32) | top[0];
      bool sticky = false;
      size_t drop = n - 64;
      for (size_t i = 0; i < drop / 32 && !sticky; i++) sticky = mag[i] != 0;
      if (!sticky && drop % 32)
        sticky = (mag[drop / 32] & ((u32(1) << (drop % 32)) - 1)) != 0;
      if (sticky) m |= 1;
      v = std::ldexp(static_cast<double>(m), static_cast<int>(drop));
    }
    if (std::isinf(v))
      PyRaise("OverflowError: int too large to convert to float");
    return neg ? -v : v;
  }
  static BigInt from_double(double d) {  // int(d): truncate toward zero; nan
                                         // and inf raise std::domain_error
    if (std::isnan(d) || std::isinf(d))
      PyRaise("ValueError: cannot convert float to integer");
    bool negv = d < 0;
    d = std::fabs(std::trunc(d));
    if (d < 1) return BigInt();
    int e;
    double f = std::frexp(d, &e);                 // d = f * 2^e、0.5 <= f < 1
    u64 m = static_cast<u64>(std::ldexp(f, 53));  // 53-bit mantissa
    BigInt r = from_u64(m);
    int sh = e - 53;
    r = sh >= 0 ? (r << static_cast<u64>(sh)) : (r >> static_cast<u64>(-sh));
    r.neg = negv && !r.mag.empty();
    return r;
  }
};

// Int: Python int in promote mode. A one-word (8-byte) value w.
//   Low bit 1: a small integer (63-bit; the value is w arithmetic-shifted
//   right by one). Low bit 0:
//   a pointer to a large integer (reference-counted BigInt).
// Invariant: heap values do not fit in 63
// bits (anything that fits is always held as a small integer).

class Int {
  using word = uintptr_t;
  struct Rep {
    long refc;
    BigInt v;
  };
  word w_;

  __attribute__((always_inline)) inline static bool fits_small(i64 v) {
    return v >= -(i64(1) << 62) && v < (i64(1) << 62);
  }
  __attribute__((always_inline)) inline static word mk_small(i64 v) {
    return (static_cast<word>(v) << 1) | 1;
  }
  __attribute__((always_inline)) inline bool small() const { return w_ & 1; }
  __attribute__((always_inline)) inline i64 sv() const {
    return static_cast<i64>(w_) >> 1;
  }
  __attribute__((always_inline)) inline Rep* rep() const {
    return reinterpret_cast<Rep*>(w_);
  }
  __attribute__((always_inline)) inline void retain() const {
    if (!(w_ & 1)) ++rep()->refc;
  }
  // Keep a few freed Reps and reuse them on the next allocation (avoid malloc
  // for repeated 64-128 bit values). Cached Reps keep their limb array
  // capacity.
  static std::vector<Rep*>& pool() {
    static std::vector<Rep*> p;
    return p;
  }
  static Rep* alloc_rep() {
    auto& p = pool();
    if (p.empty()) return new Rep{1, BigInt()};
    Rep* r = p.back();
    p.pop_back();
    r->refc = 1;
    return r;
  }
  static void free_rep(Rep* r) {
    auto& p = pool();
    if (p.size() < 4096 && r->v.mag.capacity() <= 64) {
      r->v.mag.clear();
      r->v.neg = false;
      p.push_back(r);
    } else {
      delete r;
    }
  }
  __attribute__((always_inline)) inline void release() {
    if (!(w_ & 1) && --rep()->refc == 0) free_rep(rep());
  }
  __attribute__((always_inline)) inline static Int raw(word w) {
    Int r;
    r.w_ = w;
    return r;
  }

  // Extract a value fitting a signed 128-bit integer (absolute value below
  // 2^127) to perform 64-128 bit arithmetic without creating a BigInt.
  using i128 = __int128;
  bool get128(i128& out) const {
    if (small()) {
      out = sv();
      return true;
    }
    const BigInt& b = rep()->v;
    const size_t n = b.mag.size();
    if (n > 4 || (n == 4 && (b.mag[3] >> 31))) return false;
    u128 v = 0;
    for (size_t i = n; i-- > 0;) v = (v << 32) | b.mag[i];
    out = b.neg ? -static_cast<i128>(v) : static_cast<i128>(v);
    return true;
  }
  static Int from128(i128 v) {
    if (v >= -(i128(1) << 62) && v < (i128(1) << 62))
      return raw(mk_small(static_cast<i64>(v)));
    const bool neg = v < 0;
    u128 m = neg ? (u128(0) - static_cast<u128>(v)) : static_cast<u128>(v);
    Rep* rp = alloc_rep();
    rp->v.neg = neg;
    while (m) {
      rp->v.mag.push_back(static_cast<u32>(m));
      m >>= 32;
    }
    Int r;
    r.w_ = reinterpret_cast<word>(
        rp);  // outside the small-integer range, so the invariant holds
    return r;
  }

  // For a small integer, put a BigInt
  // in tmp and return it; for a large integer, return the reference as-is
  const BigInt& big(BigInt& tmp) const {
    if (small()) {
      tmp = BigInt(sv());
      return tmp;
    }
    return rep()->v;
  }

 public:
  __attribute__((always_inline)) inline Int() : w_(1) {}
  __attribute__((always_inline)) inline Int(
      i64 v) {  // NOLINT: allow implicit conversion
    if (fits_small(v)) {
      w_ = mk_small(v);
      return;
    }
    Rep* rp = alloc_rep();
    rp->v = BigInt(v);
    w_ = reinterpret_cast<word>(rp);
  }
  __attribute__((always_inline)) inline Int(int v) : Int(static_cast<i64>(v)) {}
  Int(BigInt b) {  // NOLINT: use a small integer when it fits in 63 bits
    if (b.fits_i64()) {
      i64 v = b.to_i64();
      if (fits_small(v)) {
        w_ = mk_small(v);
        return;
      }
    }
    Rep* rp = alloc_rep();
    rp->v = std::move(b);
    w_ = reinterpret_cast<word>(rp);
  }
  __attribute__((always_inline)) inline Int(const Int& o) : w_(o.w_) {
    retain();
  }
  __attribute__((always_inline)) inline Int(Int&& o) noexcept : w_(o.w_) {
    o.w_ = 1;
  }
  __attribute__((always_inline)) inline Int& operator=(const Int& o) {
    o.retain();
    release();
    w_ = o.w_;
    return *this;
  }
  __attribute__((always_inline)) inline Int& operator=(Int&& o) noexcept {
    if (this != &o) {
      release();
      w_ = o.w_;
      o.w_ = 1;
    }
    return *this;
  }
  __attribute__((always_inline)) inline ~Int() { release(); }

  // Explicit conversions:
  // (double)x, (int64_t)x, static_cast<size_t>(x), (bool)x. Out-of-range values
  // raise OverflowError
  template <typename T, typename = std::enable_if_t<std::is_arithmetic_v<T>>>
  explicit operator T() const {
    if constexpr (std::is_same_v<T, bool>)
      return !is_zero();
    else if constexpr (std::is_floating_point_v<T>)
      return static_cast<T>(to_double());
    else
      return static_cast<T>(checked_i64());
  }

  __attribute__((always_inline)) inline bool is_small() const {
    return small();
  }
  __attribute__((always_inline)) inline bool is_zero() const { return w_ == 1; }
  __attribute__((always_inline)) inline int sign() const {
    if (small()) return sv() < 0 ? -1 : (sv() > 0 ? 1 : 0);
    return rep()->v.sign();
  }
  BigInt to_big() const {
    BigInt t;
    return big(t);
  }
  __attribute__((always_inline)) inline bool fits_i64() const {
    return small() || rep()->v.fits_i64();
  }
  __attribute__((always_inline)) inline i64 to_i64() const {
    return small() ? sv() : rep()->v.to_i64();
  }  // valid when fits_i64()

  // ---- arithmetic
  friend __attribute__((always_inline)) inline Int operator+(const Int& a,
                                                             const Int& b) {
    if (a.w_ & b.w_ & 1) {
      i64 r;
      if (!__builtin_add_overflow(static_cast<i64>(a.w_),
                                  static_cast<i64>(b.w_ - 1), &r))
        return raw(static_cast<word>(r));
    }
    return add_slow(a, b);
  }
  friend __attribute__((always_inline)) inline Int operator-(const Int& a,
                                                             const Int& b) {
    if (a.w_ & b.w_ & 1) {
      i64 r;
      if (!__builtin_sub_overflow(static_cast<i64>(a.w_),
                                  static_cast<i64>(b.w_ - 1), &r))
        return raw(static_cast<word>(r));
    }
    return sub_slow(a, b);
  }
  friend __attribute__((always_inline)) inline Int operator*(const Int& a,
                                                             const Int& b) {
    if (a.w_ & b.w_ & 1) {
      i64 r;
      if (!__builtin_mul_overflow(a.sv(), static_cast<i64>(b.w_ - 1), &r))
        return raw(static_cast<word>(r) | 1);
    }
    return mul_slow(a, b);
  }
  friend Int operator-(const Int& a) {
    if (a.small())
      return Int(-a.sv());  // -(-2^62) does not fit a small integer; Int(i64)
                            // handles it
    return Int(-a.rep()->v);
  }
  friend Int abs(const Int& a) { return a.sign() < 0 ? -a : a; }
  static void floordivmod(const Int& a, const Int& b, Int& q, Int& r) {
    if (b.is_zero()) PyRaise("ZeroDivisionError");
    if (a.small() && b.small()) {
      i64 x = a.sv(), y = b.sv();
      i64 qq = x / y, rr = x % y;
      if (rr != 0 && ((rr < 0) != (y < 0))) {
        qq--;
        rr += y;
      }
      q = Int(qq);
      r = Int(rr);
      return;
    }
    i128 x128, y128;
    if (a.get128(x128) && b.get128(y128)) {
      i128 qq = x128 / y128, rr = x128 % y128;
      if (rr != 0 && ((rr < 0) != (y128 < 0))) {
        qq--;
        rr += y128;
      }
      q = from128(qq);
      r = from128(rr);
      return;
    }
    BigInt t1, t2, bq, br;
    BigInt::floordivmod(a.big(t1), b.big(t2), bq, br);
    q = Int(std::move(bq));
    r = Int(std::move(br));
  }
  friend Int operator/(const Int& a, const Int& b) {
    Int q, r;
    floordivmod(a, b, q, r);
    return q;
  }
  friend Int operator%(const Int& a, const Int& b) {
    Int q, r;
    floordivmod(a, b, q, r);
    return r;
  }

  // ---- comparison
  friend int compare(const Int& a, const Int& b) {
    if (a.w_ & b.w_ & 1) {
      i64 x = static_cast<i64>(a.w_), y = static_cast<i64>(b.w_);
      return (x > y) - (x < y);
    }
    // Large integers are outside the small-integer range (invariant), so the
    // sign decides
    if (a.small()) return b.rep()->v.sign() > 0 ? -1 : 1;
    if (b.small()) return a.rep()->v.sign() > 0 ? 1 : -1;
    return compare(a.rep()->v, b.rep()->v);
  }
  friend __attribute__((always_inline)) inline bool operator==(const Int& a,
                                                               const Int& b) {
    if (a.w_ & b.w_ & 1) return a.w_ == b.w_;
    if (a.small() != b.small())
      return false;  // invariant: a large integer never equals a small one
    return a.rep()->v == b.rep()->v;
  }
  friend __attribute__((always_inline)) inline bool operator!=(const Int& a,
                                                               const Int& b) {
    return !(a == b);
  }
  friend __attribute__((always_inline)) inline bool operator<(const Int& a,
                                                              const Int& b) {
    if (a.w_ & b.w_ & 1) return static_cast<i64>(a.w_) < static_cast<i64>(b.w_);
    return compare(a, b) < 0;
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
    if (n.sign() < 0) PyRaise("ValueError: negative shift count");
    if (a.is_zero()) return Int();
    if (!n.small() || n.sv() > (i64(1) << 40))
      PyRaise("OverflowError: shift count too large");
    u64 c = static_cast<u64>(n.sv());
    if (a.small() && c < 62) {
      i64 v = a.sv();
      i64 r = static_cast<i64>(static_cast<u64>(v) << c);
      if ((r >> c) == v)
        return Int(r);  // Int(i64) decides whether it fits in 63 bits
    }
    i128 x;
    if (c < 126 &&
        a.get128(x)) {  // if it fits in 128 bits, avoid creating a BigInt
      const i128 lim = i128(1) << (126 - c);
      if (x > -lim && x < lim)
        return from128(static_cast<i128>(static_cast<u128>(x) << c));
    }
    BigInt t;
    return Int(a.big(t) << c);
  }
  friend Int operator>>(const Int& a, const Int& n) {
    if (n.sign() < 0) PyRaise("ValueError: negative shift count");
    if (a.is_zero()) return Int();
    if (!n.small())
      return a.sign() < 0 ? Int(-1)
                          : Int();  // huge shift: 0 (or -1 when negative)
    u64 c = static_cast<u64>(n.sv());
    if (a.small()) return Int(a.sv() >> (c > 63 ? 63 : c));
    i128 x;
    if (a.get128(x)) return from128(x >> (c > 127 ? 127 : c));
    BigInt t;
    return Int(a.big(t) >> c);
  }
  friend __attribute__((always_inline)) inline Int operator&(const Int& a,
                                                             const Int& b) {
    if (a.w_ & b.w_ & 1)
      return raw(a.w_ & b.w_);  // signed 63-bit AND works on the encoding as-is
    i128 x, y;
    if (a.get128(x) && b.get128(y)) return from128(x & y);
    BigInt t1, t2;
    return Int(a.big(t1) & b.big(t2));
  }
  friend __attribute__((always_inline)) inline Int operator|(const Int& a,
                                                             const Int& b) {
    if (a.w_ & b.w_ & 1) return raw(a.w_ | b.w_);
    i128 x, y;
    if (a.get128(x) && b.get128(y)) return from128(x | y);
    BigInt t1, t2;
    return Int(a.big(t1) | b.big(t2));
  }
  friend __attribute__((always_inline)) inline Int operator^(const Int& a,
                                                             const Int& b) {
    if (a.w_ & b.w_ & 1) return raw((a.w_ ^ b.w_) | 1);
    i128 x, y;
    if (a.get128(x) && b.get128(y)) return from128(x ^ y);
    BigInt t1, t2;
    return Int(a.big(t1) ^ b.big(t2));
  }
  void AssignBitOp(const Int& other, char op) {
    if (small() || rep()->refc != 1 ||
        (!other.small() && rep() == other.rep()) || rep()->v.neg ||
        other.sign() < 0) {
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
    const BigInt& rhs = other.big(temporary);
    Mag& left = rep()->v.mag;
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
    trim(left);
    if (rep()->v.fits_i64()) {
      i64 value = rep()->v.to_i64();
      if (fits_small(value)) *this = Int(value);
    }
  }
  void AssignArithmetic(const Int& other, char op) {
    if (small() || rep()->refc != 1 ||
        (!other.small() && rep() == other.rep())) {
      if (op == '+') {
        *this = *this + other;
      } else if (op == '-') {
        *this = *this - other;
      } else {
        *this = *this * other;
      }
      return;
    }
    if (other.small()) {
      i128 a, result;
      if (get128(a)) {
        const i128 b = other.sv();
        const bool overflow = op == '+' ? __builtin_add_overflow(a, b, &result)
                              : op == '-'
                                  ? __builtin_sub_overflow(a, b, &result)
                                  : __builtin_mul_overflow(a, b, &result);
        if (!overflow) {
          if (result >= -(i128(1) << 62) && result < (i128(1) << 62)) {
            *this = Int(static_cast<i64>(result));
          } else {
            const bool neg = result < 0;
            u128 magnitude = neg ? u128(0) - static_cast<u128>(result)
                                 : static_cast<u128>(result);
            Mag& limbs = rep()->v.mag;
            size_t index = 0;
            while (magnitude) {
              if (index == limbs.size()) limbs.push_back(0);
              limbs[index++] = static_cast<u32>(magnitude);
              magnitude >>= 32;
            }
            limbs.resize(index);
            rep()->v.neg = neg;
          }
          return;
        }
      }
    }
    BigInt temporary;
    const BigInt& rhs = other.big(temporary);
    BigInt& value = rep()->v;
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
      u64 carry = 0;
      for (u32& limb : left) {
        carry += static_cast<u64>(limb) * right[0];
        limb = static_cast<u32>(carry);
        carry >>= 32;
      }
      if (carry) left.push_back(static_cast<u32>(carry));
      value.neg = value.neg != rhs.neg;
    } else {
      const bool rhs_negative = rhs.neg != (op == '-');
      if (value.neg == rhs_negative || right.empty()) {
        const size_t n = std::max(left.size(), right.size());
        left.resize(n, 0);
        u64 carry = 0;
        for (size_t i = 0; i < n; ++i) {
          carry +=
              static_cast<u64>(left[i]) + (i < right.size() ? right[i] : 0);
          left[i] = static_cast<u32>(carry);
          carry >>= 32;
        }
        if (carry) left.push_back(static_cast<u32>(carry));
      } else {
        const int cmp = cmp_mag(left, right);
        const bool reverse = cmp < 0;
        if (reverse) left.resize(right.size(), 0);
        i64 borrow = 0;
        for (size_t i = 0; i < left.size(); ++i) {
          const i64 a = left[i];
          const i64 b = i < right.size() ? right[i] : 0;
          const i64 difference = (reverse ? b - a : a - b) - borrow;
          left[i] = static_cast<u32>(difference);
          borrow = difference < 0;
        }
        if (reverse) value.neg = rhs_negative;
      }
    }
    trim(left);
    if (value.fits_i64()) {
      i64 result = value.to_i64();
      if (fits_small(result)) *this = Int(result);
    }
  }
  void AssignShift(const Int& count, bool left_shift) {
    if (small() || rep()->refc != 1 || rep()->v.neg) {
      *this = left_shift ? *this << count : *this >> count;
      return;
    }
    const u64 shift = static_cast<u64>(count.to_i64());
    const size_t words = static_cast<size_t>(shift / 32);
    const unsigned bits = static_cast<unsigned>(shift % 32);
    Mag& mag = rep()->v.mag;
    const size_t old_size = mag.size();
    if (left_shift) {
      mag.resize(old_size + words + (bits != 0), 0);
      for (size_t i = old_size; i-- > 0;) mag[i + words] = mag[i];
      std::fill(mag.begin(), mag.begin() + words, 0);
      if (bits != 0) {
        u64 carry = 0;
        for (size_t i = words; i < old_size + words; ++i) {
          carry |= static_cast<u64>(mag[i]) << bits;
          mag[i] = static_cast<u32>(carry);
          carry >>= 32;
        }
        mag[old_size + words] = static_cast<u32>(carry);
      }
    } else {
      if (words >= old_size) {
        *this = Int(0);
        return;
      }
      const size_t size = old_size - words;
      for (size_t i = 0; i < size; ++i) {
        u64 value = mag[i + words];
        if (i + words + 1 < old_size)
          value |= static_cast<u64>(mag[i + words + 1]) << 32;
        mag[i] = static_cast<u32>(value >> bits);
      }
      mag.resize(size);
    }
    trim(mag);
    if (rep()->v.fits_i64()) {
      i64 value = rep()->v.to_i64();
      if (fits_small(value)) *this = Int(value);
    }
  }
  void AssignDivMod(const Int& divisor, bool modulo) {
    if (small() || rep()->refc != 1 || rep()->v.neg || !divisor.small() ||
        divisor.sv() <= 0 || static_cast<u64>(divisor.sv()) > UINT32_MAX) {
      *this = modulo ? *this % divisor : *this / divisor;
      return;
    }
    const u32 d = static_cast<u32>(divisor.sv());
    Mag& mag = rep()->v.mag;
    u64 remainder = 0;
    for (size_t i = mag.size(); i-- > 0;) {
      const u64 current = (remainder << 32) | mag[i];
      if (!modulo) mag[i] = static_cast<u32>(current / d);
      remainder = current % d;
    }
    if (modulo) {
      *this = Int(static_cast<i64>(remainder));
      return;
    }
    trim(mag);
    if (rep()->v.fits_i64()) {
      i64 value = rep()->v.to_i64();
      if (fits_small(value)) *this = Int(value);
    }
  }
  friend Int operator~(const Int& a) {
    if (a.small()) return Int(~a.sv());
    return Int(~a.rep()->v);
  }

  // ---- powers and number theory
  static Int pow(const Int& a, const Int& e) {  // e >= 0
    if (e.sign() < 0) PyRaise("ValueError: negative exponent");
    BigInt t1, t2;
    if (a.small() && (a.sv() == 0 || a.sv() == 1))
      return e.is_zero() ? Int(1) : a;
    if (!e.small()) PyRaise("OverflowError: exponent too large");
    return Int(BigInt::pow(a.big(t1), e.big(t2)));
  }
  static Int powmod(const Int& a, const Int& e, const Int& m) {
    // For a positive modulus fitting 63 bits and a nonnegative 64-bit exponent,
    // compute with 128-bit products (without creating a BigInt)
    if (m.fits_i64() && m.sign() > 0 && e.fits_i64() && e.sign() >= 0) {
      const u64 mod = static_cast<u64>(m.to_i64());
      u64 base = static_cast<u64>((a % m).to_i64());  // 0 <= base < mod
      u64 exp = static_cast<u64>(e.to_i64());
      if (mod & 1) {  // odd modulus: Montgomery multiplication (avoids 128-bit
                      // remainders)
        u64 inv =
            mod;  // mod^-1 mod 2^64 (double the bit count by Newton iteration)
        for (int i = 0; i < 6; i++) inv *= 2 - mod * inv;
        const u64 ninv = 0 - inv;  // -mod^-1 mod 2^64
        auto redc = [&](u128 t) -> u64 {
          const u64 mm = static_cast<u64>(t) * ninv;
          u64 u = static_cast<u64>((t + static_cast<u128>(mm) * mod) >> 64);
          return u >= mod ? u - mod : u;
        };
        u64 bm = static_cast<u64>((static_cast<u128>(base) << 64) %
                                  mod);  // base * R mod mod
        u64 rm = static_cast<u64>((static_cast<u128>(1) << 64) %
                                  mod);  // 1 * R mod mod
        while (exp) {
          if (exp & 1) rm = redc(static_cast<u128>(rm) * bm);
          exp >>= 1;
          if (exp) bm = redc(static_cast<u128>(bm) * bm);
        }
        return Int(static_cast<i64>(redc(rm)));
      }
      u64 result = 1 % mod;
      while (exp) {
        if (exp & 1)
          result = static_cast<u64>(static_cast<u128>(result) * base % mod);
        exp >>= 1;
        if (exp) base = static_cast<u64>(static_cast<u128>(base) * base % mod);
      }
      return Int(static_cast<i64>(result));
    }
    BigInt t1, t2, t3;
    return Int(BigInt::powmod(a.big(t1), e.big(t2), m.big(t3)));
  }
  static Int gcd(const Int& a, const Int& b) {
    // If it fits in 64 bits, use binary Euclid (without creating a BigInt)
    if (a.fits_i64() && b.fits_i64()) {
      const i64 x = a.to_i64(), y = b.to_i64();
      u64 u = x < 0 ? (u64(0) - static_cast<u64>(x)) : static_cast<u64>(x);
      u64 v = y < 0 ? (u64(0) - static_cast<u64>(y)) : static_cast<u64>(y);
      if (u == 0) return from_u64_value(v);
      if (v == 0) return from_u64_value(u);
      const int shift = __builtin_ctzll(u | v);
      u >>= __builtin_ctzll(u);
      while (v != 0) {
        v >>= __builtin_ctzll(v);
        if (u > v) std::swap(u, v);
        v -= u;
      }
      return from_u64_value(u << shift);
    }
    BigInt t1, t2;
    return Int(BigInt::gcd(a.big(t1), b.big(t2)));
  }
  static Int from_u64_value(u64 m) { return from128(static_cast<i128>(m)); }
  static Int isqrt(const Int& a) {
    BigInt t;
    return Int(BigInt::isqrt(a.big(t)));
  }

  // ---- conversions
  std::string to_string(int base = 10) const {
    if (small() && base == 10) return std::to_string(sv());
    BigInt t;
    return big(t).to_string(base);
  }
  static Int from_string(std::string_view s, int base = 10) {
    return Int(BigInt::from_string(s, base));
  }
  i64 hash() const {
    if (small()) {
      i64 v = sv();
      const i64 P = (i64(1) << 61) - 1;
      if (v > -P && v < P) return v == -1 ? -2 : v;
    }
    BigInt t;
    return big(t).hash();
  }
  double to_double() const {
    if (small()) return static_cast<double>(sv());
    return rep()->v.to_double();
  }
  static Int from_double(double d) { return Int(BigInt::from_double(d)); }
  // (x >> k) & 1, with k >= 0
  Int bit_at(const Int& k) const {
    if (k.sign() < 0) PyRaise("ValueError: negative shift count");
    if (!k.small() || k.sv() >= (i64(1) << 62))
      return Int(sign() < 0 ? 1 : 0);  // huge shift: only the sign remains
    const u64 c = static_cast<u64>(k.sv());
    if (small()) return Int(static_cast<i64>((sv() >> (c > 63 ? 63 : c)) & 1));
    return Int(static_cast<i64>(rep()->v.bit_at(c)));
  }
  size_t bit_length() const {
    if (small()) {
      i64 v = sv();
      u64 m = v < 0 ? static_cast<u64>(-v) : static_cast<u64>(v);
      return m ? 64 - __builtin_clzll(m) : 0;
    }
    return rep()->v.bit_length();
  }
  size_t bit_count() const {
    if (small()) {
      i64 v = sv();
      return __builtin_popcountll(v < 0 ? static_cast<u64>(-v)
                                        : static_cast<u64>(v));
    }
    return rep()->v.bit_count();
  }
  // Conversion to int64_t (out of range raises std::overflow_error; used for
  // indices, range, etc.)
  i64 checked_i64() const {
    if (small()) return sv();
    if (rep()->v.fits_i64()) return rep()->v.to_i64();
    PyRaise("OverflowError: Python int too large to convert to C long");
  }

 private:
  static Int add_slow(const Int& a, const Int& b) {
    i128 x, y, r;
    if (a.get128(x) && b.get128(y) && !__builtin_add_overflow(x, y, &r))
      return from128(r);
    BigInt t1, t2;
    return Int(a.big(t1) + b.big(t2));
  }
  static Int sub_slow(const Int& a, const Int& b) {
    i128 x, y, r;
    if (a.get128(x) && b.get128(y) && !__builtin_sub_overflow(x, y, &r))
      return from128(r);
    BigInt t1, t2;
    return Int(a.big(t1) - b.big(t2));
  }
  static Int mul_slow(const Int& a, const Int& b) {
    i128 x, y, r;
    if (a.get128(x) && b.get128(y) && !__builtin_mul_overflow(x, y, &r))
      return from128(r);
    BigInt t1, t2;
    return Int(a.big(t1) * b.big(t2));
  }
};

}  // namespace big

using Int = big::Int;
#endif  // COMPETITIVE_TRANSPILER_INT_PROMOTE

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_00B_BIGINT_H_
