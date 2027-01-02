// ---------------------------------------------------------------------------
// Dict
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_DICT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_DICT_H_
#include <functional>
#include "containers.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {
// Hash function for dict keys and set elements (tuples are supported).
template <typename T>
struct Hasher {
  size_t operator()(const T& value) const { return std::hash<T>()(value); }
};

// Numeric hashes follow CPython: the exact value modulo 2^61 - 1 (negatives
// get a sign, and -1 becomes -2, since -1 is reserved). Equal int, float,
// bool and complex values therefore hash alike: 1, 1.0, True and 1+0j are
// the same dict key, with no int64 range limit on integral floats.
// Hasher<Int> (bigint mode, below) implements the same int64 formula
// through Int::Hash().
template <>
struct Hasher<int64_t> {
  size_t operator()(int64_t value) const {
    constexpr uint64_t kModulus = (uint64_t{1} << 61) - 1;
    const uint64_t magnitude = value < 0
                                   ? static_cast<uint64_t>(-(value + 1)) + 1
                                   : static_cast<uint64_t>(value);
    int64_t hashed = static_cast<int64_t>(magnitude % kModulus);
    if (value < 0) hashed = -hashed;
    return static_cast<size_t>(hashed == -1 ? -2 : hashed);
  }
};

template <>
struct Hasher<double> {
  size_t operator()(double value) const {
    return static_cast<size_t>(HashValue(value));
  }

 private:
  static int64_t HashValue(double value) {
    constexpr uint64_t kModulus = (uint64_t{1} << 61) - 1;
    if (std::isnan(value)) return 0;
    if (std::isinf(value)) return value > 0 ? 314159 : -314159;
    if (value == 0.0) return 0;  // also normalizes -0.0
    int exponent = 0;
    const double mantissa = std::frexp(std::fabs(value), &exponent);
    // The scaled mantissa is an integer: the exact significand of the
    // double, so value == significand * 2^exponent exactly.
    const uint64_t significand =
        static_cast<uint64_t>(std::ldexp(mantissa, 53));
    exponent -= 53;
    // 2^61 == 1 (mod kModulus), so only the exponent modulo 61 matters.
    const int shift = ((exponent % 61) + 61) % 61;
    const uint64_t hashed = static_cast<uint64_t>(
        (static_cast<unsigned __int128>(significand % kModulus) *
         (uint64_t{1} << shift)) %
        kModulus);
    int64_t result = static_cast<int64_t>(hashed);
    if (value < 0) result = -result;
    return result == -1 ? -2 : result;
  }
};

template <>
struct Hasher<float> {
  size_t operator()(float value) const {
    return Hasher<double>()(static_cast<double>(value));
  }
};

#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
template <>
struct Hasher<Complex> {
  size_t operator()(const Complex& value) const {
    // A zero imaginary part (including -0.0) hashes like the real part
    // alone, so 1+0j matches 1, 1.0 and True as a key.
    if (value.imag() == 0.0) return Hasher<double>()(value.real());
    const uint64_t hashed =
        static_cast<uint64_t>(Hasher<double>()(value.real())) +
        static_cast<uint64_t>(Hasher<double>()(value.imag())) * 1000003ULL;
    return hashed == ~uint64_t{0} ? ~uint64_t{0} - 1 : hashed;
  }
};
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
template <>
struct Hasher<Int> {
  size_t operator()(const Int& value) const {
    return static_cast<size_t>(value.Hash());
  }
};
#endif

template <>
struct Hasher<NoneType> {
  size_t operator()(NoneType) const {
    return static_cast<size_t>(0x9e3779b97f4a7c15ULL);
  }
};

template <typename T>
struct Hasher<std::optional<T>> {
  size_t operator()(const std::optional<T>& value) const {
    return value ? Hasher<T>()(*value) : Hasher<NoneType>()(NoneType{});
  }
};

template <typename... Ts>
struct Hasher<std::tuple<Ts...>> {
  size_t operator()(const std::tuple<Ts...>& value) const {
    return Combine(value, std::index_sequence_for<Ts...>());
  }

 private:
  template <size_t... I>
  static size_t Combine(const std::tuple<Ts...>& value,
                        std::index_sequence<I...>) {
    size_t seed = 0;
    ((seed ^=
      Hasher<std::tuple_element_t<I, std::tuple<Ts...>>>()(std::get<I>(value)) +
      0x9e3779b97f4a7c15ULL + (seed << 6) + (seed >> 2)),
     ...);
    return seed;
  }
};

// A Python dict. Keeps insertion order. Copying a Dict copies the handle, so
// the mutating methods are const: a const handle still shares its contents.
template <typename K, typename V>
class Dict {
 public:
  using Entry = std::pair<K, V>;

  // mode: 0 = dict, 1 = defaultdict (a missing key is inserted with V()),
  // 2 = Counter (a missing key reads as V() without being inserted).
  Dict() : impl_(std::make_shared<Impl>()) {}
  explicit Dict(int mode) : impl_(std::make_shared<Impl>()) {
    impl_->mode = mode;
  }

  int Mode() const { return impl_->mode; }

  // defaultdict(lambda: ...): the function that makes the initial value.
  void SetFactory(std::function<V()> factory) const {
    impl_->factory = std::move(factory);
  }
  void CopyFactoryFrom(const Dict& other) const {
    impl_->factory = other.impl_->factory;
  }
  V Default() const { return impl_->factory ? impl_->factory() : V(); }

  int64_t size() const { return static_cast<int64_t>(impl_->live); }

  // Returns the entry for |key|, or nullptr. Invalidated by insertions.
  Entry* Find(const K& key) const {
    const size_t p = FindSlot(key);
    return p == kNoSlot ? nullptr : &impl_->entries[impl_->slots[p] - 1];
  }

  // The most recently inserted live entry, or nullptr (for popitem).
  const Entry* LastEntry() const {
    for (size_t i = impl_->entries.size(); i-- > 0;) {
      if (impl_->alive[i]) return &impl_->entries[i];
    }
    return nullptr;
  }

  // Returns the value for |key|, inserting |init| first if it is missing.
  V& Upsert(const K& key, const V& init) const {
    const size_t found = FindSlot(key);
    if (found != kNoSlot) return impl_->entries[impl_->slots[found] - 1].second;
    // The key is new. Rebuild first when half of the slots are used (live
    // entries and tombstones).
    if ((impl_->used + 1) * 2 > impl_->slots.size()) Rebuild();
    impl_->entries.emplace_back(key, init);
    impl_->alive.push_back(1);
    ++impl_->live;
    Place(impl_->entries.back().first,
          static_cast<uint32_t>(impl_->entries.size()));
    return impl_->entries.back().second;
  }

  bool Erase(const K& key) const {
    const size_t p = FindSlot(key);
    if (p == kNoSlot) return false;
    impl_->alive[impl_->slots[p] - 1] = 0;
    impl_->slots[p] =
        kTombstone;  // keeps the probe sequences of other keys intact
    --impl_->live;
    CompactIfSparse();
    return true;
  }

  void Clear() const {
    impl_->entries.clear();
    impl_->alive.clear();
    impl_->slots.clear();
    impl_->mask = 0;
    impl_->used = 0;
    impl_->live = 0;
  }

  // Calls f(entry) for each live entry in insertion order.
  template <typename F>
  void ForEach(F f) const {
    for (size_t i = 0; i < impl_->entries.size(); ++i) {
      if (impl_->alive[i]) f(impl_->entries[i]);
    }
  }

 private:
  struct Impl {
    std::vector<Entry> entries;
    std::vector<char> alive;
    // The index: an open-addressing table (linear probing, a power-of-two size,
    // at most half used). A slot holds 0 (empty), kTombstone (erased), or
    // (position in entries) + 1.
    std::vector<uint32_t> slots;
    size_t mask = 0;
    size_t used = 0;  // slots that are not empty (live entries and tombstones)
    size_t live = 0;
    int mode = 0;
    std::function<V()> factory;
  };

  void CompactIfSparse() const {
    if (impl_->entries.size() < 32 || impl_->live * 2 >= impl_->entries.size())
      return;
    std::vector<Entry> entries;
    entries.reserve(impl_->live);
    for (size_t i = 0; i < impl_->entries.size(); ++i) {
      if (impl_->alive[i]) entries.push_back(std::move(impl_->entries[i]));
    }
    impl_->entries = std::move(entries);
    impl_->alive.assign(impl_->entries.size(), 1);
    Rebuild();
  }

  static constexpr uint32_t kTombstone = 0xFFFFFFFFu;
  static constexpr size_t kNoSlot = static_cast<size_t>(-1);

  // The hash is mixed (splitmix64) so that keys with a regular pattern
  // (multiples of a prime or of a power of two, consecutive numbers) do not
  // gather in a few slots. The order of iteration comes from |entries|, not
  // from the hash.
  static size_t Home(const K& key, size_t mask) {
    uint64_t x =
        static_cast<uint64_t>(Hasher<K>()(key)) + 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    x ^= x >> 31;
    return static_cast<size_t>(x) & mask;
  }

  // The slot that holds |key|, or kNoSlot.
  size_t FindSlot(const K& key) const {
    if (impl_->slots.empty()) return kNoSlot;
    size_t p = Home(key, impl_->mask);
    for (;;) {
      const uint32_t s = impl_->slots[p];
      if (s == 0) return kNoSlot;
      if (s != kTombstone && impl_->entries[s - 1].first == key) return p;
      p = (p + 1) & impl_->mask;
    }
  }

  // Puts the (position + 1) of a key that is not in the table into the first
  // empty or erased slot of its probe sequence.
  void Place(const K& key, uint32_t position_plus_1) const {
    size_t p = Home(key, impl_->mask);
    while (impl_->slots[p] != 0 && impl_->slots[p] != kTombstone)
      p = (p + 1) & impl_->mask;
    if (impl_->slots[p] == 0) ++impl_->used;
    impl_->slots[p] = position_plus_1;
  }

  // Rebuilds the table from the live entries, with room for at least four times
  // as many keys.
  void Rebuild() const {
    size_t n = 8;
    while (n < 4 * (impl_->live + 1)) n *= 2;
    impl_->slots.assign(n, 0);
    impl_->mask = n - 1;
    impl_->used = 0;
    for (size_t i = 0; i < impl_->entries.size(); ++i) {
      if (impl_->alive[i])
        Place(impl_->entries[i].first, static_cast<uint32_t>(i + 1));
    }
  }

  std::shared_ptr<Impl> impl_;

 public:
  const void* Id() const { return impl_.get(); }
};

template <typename K, typename V>
Dict<K, V> MakeDict(std::initializer_list<std::pair<K, V>> values) {
  Dict<K, V> result;
  for (const auto& kv : values) result.Upsert(kv.first, kv.second) = kv.second;
  return result;
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_DICT_H_
