// ---------------------------------------------------------------------------
// Containers

// std::vector<bool> cannot hand out references, so List<bool> stores Bool8.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_01_CONTAINERS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_01_CONTAINERS_H_
#include "00_prelude.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

class Bool8 {
 public:
  Bool8() = default;
  Bool8(bool value) : value_(value) {}  // NOLINT: implicit by design.
  operator bool() const { return value_; }
  Bool8& operator=(bool value) {
    value_ = value;
    return *this;
  }

 private:
  bool value_ = false;
};

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
// True == 1, etc. Compare Bool8 and Int (convert bool to Int)
// (A template avoids being a candidate through conversion from bool.)
template <typename B, typename = std::enable_if_t<std::is_same_v<B, Bool8>>>
bool operator==(const B& a, const Int& b) {
  return Int(static_cast<bool>(a) ? 1 : 0) == b;
}
template <typename B, typename = std::enable_if_t<std::is_same_v<B, Bool8>>>
bool operator==(const Int& a, const B& b) {
  return b == a;
}
template <typename B, typename = std::enable_if_t<std::is_same_v<B, Bool8>>>
bool operator!=(const B& a, const Int& b) {
  return !(a == b);
}
template <typename B, typename = std::enable_if_t<std::is_same_v<B, Bool8>>>
bool operator!=(const Int& a, const B& b) {
  return !(b == a);
}
// True + 1, etc. (compute with bool as Int)
template <typename B, typename = std::enable_if_t<std::is_same_v<B, Bool8>>>
Int operator+(const Int& a, const B& b) {
  return a + Int(static_cast<bool>(b) ? 1 : 0);
}
template <typename B, typename = std::enable_if_t<std::is_same_v<B, Bool8>>>
Int operator+(const B& a, const Int& b) {
  return Int(static_cast<bool>(a) ? 1 : 0) + b;
}
template <typename B, typename = std::enable_if_t<std::is_same_v<B, Bool8>>>
Int operator*(const Int& a, const B& b) {
  return a * Int(static_cast<bool>(b) ? 1 : 0);
}
template <typename B, typename = std::enable_if_t<std::is_same_v<B, Bool8>>>
Int operator*(const B& a, const Int& b) {
  return Int(static_cast<bool>(a) ? 1 : 0) * b;
}
#endif

template <typename T>
struct Storage {
  using Type = T;
};
template <>
struct Storage<bool> {
  using Type = Bool8;
};

// A Python list. Copying a List copies the handle, not the elements.
template <typename T>
class List {
 public:
  using Slot = typename Storage<T>::Type;

  List() : items_(std::make_shared<std::vector<Slot>>()) {}

  int64_t size() const { return static_cast<int64_t>(items_->size()); }
  std::vector<Slot>& vec() const { return *items_; }
  const void* Id() const { return items_.get(); }

 private:
  std::shared_ptr<std::vector<Slot>> items_;
};

// list[int] -> list[float] and the like: a new list with converted elements.
template <typename T, typename U>
List<T> ConvertList(const List<U>& list) {
  List<T> result;
  result.vec().reserve(list.vec().size());
  for (const auto& x : list.vec())
    result.vec().push_back(static_cast<T>(
        x));  // Some types, such as Int to double, do not convert implicitly
  return result;
}

template <typename T>
struct ListElemTraits {
  static constexpr bool is_list = false;
};

template <typename T>
struct ListElemTraits<List<T>> {
  static constexpr bool is_list = true;
  using elem = T;
};

template <typename T>
struct OptionalTraits {
  static constexpr bool is_optional = false;
};

template <typename T>
struct OptionalTraits<std::optional<T>> {
  static constexpr bool is_optional = true;
  using elem = T;
};

template <typename T, typename U>
List<T> ConvertListDeep(const List<U>& list);

// Element-wise conversion that also descends into nested lists (None -> empty
// optional, int -> float, ...).
template <typename T, typename U>
T ConvertValue(const U& x) {
  if constexpr (ListElemTraits<T>::is_list) {
    return ConvertListDeep<typename ListElemTraits<T>::elem>(x);
  } else {
    return static_cast<T>(x);
  }
}

template <typename T>
T ConvertValue(const NoneType&) {
  if constexpr (OptionalTraits<T>::is_optional) {
    return std::nullopt;
  } else {
    return T{};
  }
}

template <typename T, typename U>
List<T> ConvertListDeep(const List<U>& list) {
  List<T> result;
  result.vec().reserve(list.vec().size());
  for (const auto& x : list.vec()) result.vec().push_back(ConvertValue<T>(x));
  return result;
}

template <typename T>
List<T> MakeList(std::initializer_list<T> values) {
  List<T> result;
  result.vec().assign(values.begin(), values.end());
  return result;
}

template <typename T>
struct Identity {
  using Type = T;
};

// Hash function for dict keys and set elements (tuples are supported).
template <typename T>
struct Hasher {
  size_t operator()(const T& value) const { return std::hash<T>()(value); }
};

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
template <>
struct Hasher<Int> {
  size_t operator()(const Int& value) const {
    return static_cast<size_t>(value.hash());
  }
};
#endif

template <typename T>
struct Hasher<std::optional<T>> {
  size_t operator()(const std::optional<T>& value) const {
    return value ? Hasher<T>()(*value)
                 : static_cast<size_t>(0x9e3779b97f4a7c15ULL);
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

struct Unit {
  bool operator==(const Unit&) const { return true; }
};

// A Python set. Iteration follows insertion order (CPython's order is
// unspecified; use sorted() when the order matters).
template <typename T>
class Set {
 public:
  int64_t size() const { return dict_.size(); }
  bool Contains(const T& value) const { return dict_.Find(value) != nullptr; }
  void Add(const T& value) const { dict_.Upsert(value, Unit()); }
  bool Erase(const T& value) const { return dict_.Erase(value); }
  void Clear() const { dict_.Clear(); }
  const void* Id() const { return dict_.Id(); }

  template <typename F>
  void ForEach(F f) const {
    dict_.ForEach([&](const typename Dict<T, Unit>::Entry& e) { f(e.first); });
  }

 private:
  Dict<T, Unit> dict_;
};

template <typename T>
Set<T> MakeSet(std::initializer_list<T> values) {
  Set<T> result;
  for (const T& v : values) result.Add(v);
  return result;
}

template <typename K, typename V>
Dict<K, V> MakeDict(std::initializer_list<std::pair<K, V>> values) {
  Dict<K, V> result;
  for (const auto& kv : values) result.Upsert(kv.first, kv.second) = kv.second;
  return result;
}

template <typename C>
bool Same(const C& a, const C& b) {
  return a.Id() == b.Id();
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_01_CONTAINERS_H_
