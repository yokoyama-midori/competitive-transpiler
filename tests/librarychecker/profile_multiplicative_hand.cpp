#include <algorithm>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <vector>

using i64 = std::int64_t;
constexpr i64 mod = 469762049;
constexpr int limit = 3300000;
using Clock = std::chrono::steady_clock;

std::vector<int> make_primes() {
  std::vector<unsigned char> sieve(limit + 1, 1);
  std::vector<int> primes;
  for (int i = 2; i <= limit; ++i) {
    if (!sieve[i]) continue;
    primes.push_back(i);
    for (i64 j = i64{i} * i; j <= limit; j += i) sieve[j] = 0;
  }
  return primes;
}

i64 triangular(i64 x) {
  i64 y = x + 1;
  if (x % 2 == 0) x /= 2;
  else y /= 2;
  return (x % mod) * (y % mod) % mod - 1;
}

struct Query {
  const std::vector<int>& primes;
  i64 n, a, b;
  i64 sq = 1;
  std::vector<i64> g_lo, g_hi;
  i64 answer = 0;

  i64 prime_sum(i64 x) const {
    return x <= sq ? g_lo[x] : g_hi[n / x];
  }

  void dfs(int i, int e, i64 prod, i64 before) {
    const i64 p = primes[i];
    i64 total = before * ((a * (e + 1) + b * p) % mod) % mod;
    const i64 lim = n / prod;
    if (lim >= p * p) dfs(i, e + 1, p * prod, before);
    const i64 cur = before * ((a * e + b * p) % mod) % mod;
    total = (total + cur * (prime_sum(lim) - g_lo[p])) % mod;
    int j = i + 1;
    const int size = static_cast<int>(primes.size());
    for (; j < size; ++j) {
      const i64 q = primes[j];
      if (q * q > lim / q) break;
      dfs(j, 1, prod * q, cur);
    }
    for (; j < size; ++j) {
      const i64 q = primes[j];
      if (q * q > lim) break;
      i64 sum = (a * 2 + b * q) % mod;
      sum += (a + b * q) % mod * (prime_sum(lim / q) - g_lo[q]);
      total = (total + cur * (sum % mod)) % mod;
    }
    answer = (answer + total) % mod;
  }

  i64 solve() {
    while ((sq + 1) * (sq + 1) <= n) ++sq;
    const auto start = Clock::now();
    std::vector<i64> c_lo(sq + 2), s_lo(sq + 2);
    std::vector<i64> c_hi(sq + 2), s_hi(sq + 2);
    for (i64 v = 1; v <= sq; ++v) {
      c_lo[v] = v - 1;
      s_lo[v] = triangular(v);
      const i64 w = n / v;
      c_hi[v] = w - 1;
      s_hi[v] = triangular(w);
    }
    for (i64 p : primes) {
      const i64 p2 = p * p;
      if (p2 > n) break;
      const i64 cp = c_lo[p - 1], sp = s_lo[p - 1];
      const i64 lim = std::min(sq, n / p2);
      for (i64 i = 1; i <= lim; ++i) {
        const i64 d = i * p;
        const i64 idx = d <= sq ? d : n / d;
        const i64 count = d <= sq ? c_hi[idx] : c_lo[idx];
        const i64 sum = d <= sq ? s_hi[idx] : s_lo[idx];
        c_hi[i] -= count - cp;
        s_hi[i] = (s_hi[i] - (sum - sp) * p) % mod;
      }
      for (i64 q = sq / p; q >= p; --q) {
        const i64 lower = q * p;
        const i64 upper = std::min(sq, lower + p - 1);
        const i64 dc = c_lo[q] - cp, ds = (s_lo[q] - sp) * p;
        for (i64 v = upper; v >= lower; --v) {
          c_lo[v] -= dc;
          s_lo[v] = (s_lo[v] - ds) % mod;
        }
      }
    }
    const auto after_sieve = Clock::now();
    g_lo.resize(sq + 2);
    g_hi.resize(sq + 2);
    for (i64 v = 1; v <= sq; ++v) {
      g_lo[v] = (a * (c_lo[v] % mod) + b * s_lo[v]) % mod;
      g_hi[v] = (a * (c_hi[v] % mod) + b * s_hi[v]) % mod;
    }
    const auto before_dfs = Clock::now();
    answer = (prime_sum(n) + 1) % mod;
    for (int i = 0; i < static_cast<int>(primes.size()); ++i) {
      const i64 p = primes[i];
      if (p * p > n) break;
      dfs(i, 1, p, 1);
    }
    const auto end = Clock::now();
    std::cerr << "sieve " << std::chrono::duration<double>(after_sieve - start).count()
              << "\ntables " << std::chrono::duration<double>(before_dfs - after_sieve).count()
              << "\ndfs " << std::chrono::duration<double>(end - before_dfs).count() << '\n';
    return (answer + mod) % mod;
  }
};

int main() {
  std::ios::sync_with_stdio(false);
  std::cin.tie(nullptr);
  const auto primes = make_primes();
  int t;
  std::cin >> t;
  while (t--) {
    i64 n, a, b;
    std::cin >> n >> a >> b;
    std::cout << Query{primes, n, a, b}.solve() << '\n';
  }
}
