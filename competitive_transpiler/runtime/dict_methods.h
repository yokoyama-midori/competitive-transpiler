// ---------------------------------------------------------------------------
// dict methods
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_DICT_METHODS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_DICT_METHODS_H_
#include "prelude.h"
#include "iter_helpers.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

template <typename K, typename V>
void SetItem(const Dict<K, V>& dict, const typename Identity<K>::Type& key,
             const typename Identity<V>::Type& value) {
  dict.Upsert(key, value) = value;
}

#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
template <typename K, typename V,
          typename = std::enable_if_t<IsInt<K> || std::is_floating_point_v<K>>>
void SetItem(const Dict<K, V>& dict, Complex key,
             const typename Identity<V>::Type& value) {
  K converted;
  if (!ComplexKey(key, converted))
    Fatal("TypeError", std::is_floating_point_v<K>
                           ? "complex key for a float-keyed dict"
                           : "complex key for an integer-keyed dict");
  SetItem(dict, converted, value);
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
template <typename V, typename Probe,
          typename = std::enable_if_t<std::is_same_v<std::decay_t<Probe>, Int>>>
void SetItem(const Dict<Complex, V>& dict, const Probe& key,
             const typename Identity<V>::Type& value) {
  Complex converted;
  if (!ComplexKey(key, converted))
    Fatal("TypeError", "int key for a complex-keyed dict");
  SetItem(dict, converted, value);
}
#endif
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS

template <typename R, typename K, typename V>
R Get(const Dict<K, V>& dict, const typename Identity<K>::Type& key,
      const R& fallback) {
  auto* entry = dict.Find(key);
  return entry == nullptr ? fallback : R(entry->second);
}

template <typename R, typename K, typename V,
          typename = std::enable_if_t<IsInt<K>>>
R Get(const Dict<K, V>& dict, double key, const R& fallback) {
  K converted;
  return IntegralFloatKey(key, converted) ? Get<R>(dict, converted, fallback)
                                          : fallback;
}

#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
// A complex key matches a plain numeric key only when it is a real number
// equal to it (1+0j matches 1, 1.0 and True), as in CPython.
template <typename R, typename K, typename V,
          typename = std::enable_if_t<IsInt<K> || std::is_floating_point_v<K>>>
R Get(const Dict<K, V>& dict, Complex key, const R& fallback) {
  K converted;
  return ComplexKey(key, converted) ? Get<R>(dict, converted, fallback)
                                    : fallback;
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
// The reverse: an int key into a complex-keyed dict.
template <typename R, typename V, typename Probe,
          typename = std::enable_if_t<std::is_same_v<std::decay_t<Probe>, Int>>>
R Get(const Dict<Complex, V>& dict, const Probe& key, const R& fallback) {
  Complex converted;
  return ComplexKey(key, converted) ? Get<R>(dict, converted, fallback)
                                    : fallback;
}
#endif
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS

// A None key is not in a dict whose keys are not Optional.
template <typename R, typename K, typename V, typename U,
          typename = std::enable_if_t<!OptionalTraits<K>::is_optional>>
R Get(const Dict<K, V>& dict, const std::optional<U>& key, const R& fallback) {
  if (!key) return fallback;
  return Get<R>(dict, *key, fallback);
}

template <typename K, typename V>
V SetDefault(const Dict<K, V>& dict, const typename Identity<K>::Type& key,
             const typename Identity<V>::Type& value) {
  return dict.Upsert(key, value);
}

template <typename K, typename V, typename = std::enable_if_t<IsInt<K>>>
V SetDefault(const Dict<K, V>& dict, double key,
             const typename Identity<V>::Type& value) {
  K converted;
  if (!IntegralFloatKey(key, converted))
    Fatal("TypeError", "float key for an integer-keyed dict");
  return SetDefault(dict, converted, value);
}

#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
template <typename K, typename V,
          typename = std::enable_if_t<IsInt<K> || std::is_floating_point_v<K>>>
V SetDefault(const Dict<K, V>& dict, Complex key,
             const typename Identity<V>::Type& value) {
  K converted;
  if (!ComplexKey(key, converted))
    Fatal("TypeError", std::is_floating_point_v<K>
                           ? "complex key for a float-keyed dict"
                           : "complex key for an integer-keyed dict");
  return SetDefault(dict, converted, value);
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
template <typename V, typename Probe,
          typename = std::enable_if_t<std::is_same_v<std::decay_t<Probe>, Int>>>
V SetDefault(const Dict<Complex, V>& dict, const Probe& key,
             const typename Identity<V>::Type& value) {
  Complex converted;
  if (!ComplexKey(key, converted))
    Fatal("TypeError", "int key for a complex-keyed dict");
  return SetDefault(dict, converted, value);
}
#endif
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS

template <typename K, typename V>
V DictPop(const Dict<K, V>& dict, const typename Identity<K>::Type& key) {
  auto* entry = dict.Find(key);
  if (entry == nullptr) RaiseKeyError(key);
  V value = entry->second;
  dict.Erase(key);
  return value;
}

template <typename K, typename V, typename = std::enable_if_t<IsInt<K>>>
V DictPop(const Dict<K, V>& dict, double key) {
  K converted;
  if (!IntegralFloatKey(key, converted)) RaiseKeyError(key);
  return DictPop(dict, converted);
}

#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
template <typename K, typename V,
          typename = std::enable_if_t<IsInt<K> || std::is_floating_point_v<K>>>
V DictPop(const Dict<K, V>& dict, Complex key) {
  K converted;
  if (!ComplexKey(key, converted)) RaiseKeyError(key);
  return DictPop(dict, converted);
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
template <typename V, typename Probe,
          typename = std::enable_if_t<std::is_same_v<std::decay_t<Probe>, Int>>>
V DictPop(const Dict<Complex, V>& dict, const Probe& key) {
  Complex converted;
  if (!ComplexKey(key, converted)) RaiseKeyError(key);
  return DictPop(dict, converted);
}
#endif
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS

template <typename K, typename V>
V DictPop(const Dict<K, V>& dict, const typename Identity<K>::Type& key,
          const typename Identity<V>::Type& fallback) {
  auto* entry = dict.Find(key);
  if (entry == nullptr) return fallback;
  V value = entry->second;
  dict.Erase(key);
  return value;
}

template <typename K, typename V, typename U,
          typename = std::enable_if_t<!OptionalTraits<K>::is_optional>>
V DictPop(const Dict<K, V>& dict, const std::optional<U>& key) {
  if (!key) RaiseKeyError(key);
  return DictPop(dict, *key);
}

template <typename K, typename V, typename U,
          typename = std::enable_if_t<!OptionalTraits<K>::is_optional>>
V DictPop(const Dict<K, V>& dict, const std::optional<U>& key,
          const typename Identity<V>::Type& fallback) {
  if (!key) return fallback;
  return DictPop(dict, *key, fallback);
}

template <typename K, typename V, typename = std::enable_if_t<IsInt<K>>>
V DictPop(const Dict<K, V>& dict, double key,
          const typename Identity<V>::Type& fallback) {
  K converted;
  return IntegralFloatKey(key, converted) ? DictPop(dict, converted, fallback)
                                          : fallback;
}

#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
template <typename K, typename V,
          typename = std::enable_if_t<IsInt<K> || std::is_floating_point_v<K>>>
V DictPop(const Dict<K, V>& dict, Complex key,
          const typename Identity<V>::Type& fallback) {
  K converted;
  return ComplexKey(key, converted) ? DictPop(dict, converted, fallback)
                                    : fallback;
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
template <typename V, typename Probe,
          typename = std::enable_if_t<std::is_same_v<std::decay_t<Probe>, Int>>>
V DictPop(const Dict<Complex, V>& dict, const Probe& key,
          const typename Identity<V>::Type& fallback) {
  Complex converted;
  return ComplexKey(key, converted) ? DictPop(dict, converted, fallback)
                                    : fallback;
}
#endif
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS

// dict.pop(key, None): the value as T (an optional of the value type), or None
// when the key is missing.
template <typename T, typename K, typename V>
T PopOpt(const Dict<K, V>& dict, const typename Identity<K>::Type& key) {
  auto* entry = dict.Find(key);
  if (entry == nullptr) return T();
  T value(entry->second);
  dict.Erase(key);
  return value;
}

template <typename T, typename K, typename V,
          typename = std::enable_if_t<IsInt<K>>>
T PopOpt(const Dict<K, V>& dict, double key) {
  K converted;
  return IntegralFloatKey(key, converted) ? PopOpt<T>(dict, converted) : T();
}

#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
template <typename T, typename K, typename V,
          typename = std::enable_if_t<IsInt<K> || std::is_floating_point_v<K>>>
T PopOpt(const Dict<K, V>& dict, Complex key) {
  K converted;
  return ComplexKey(key, converted) ? PopOpt<T>(dict, converted) : T();
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
template <typename T, typename V, typename Probe,
          typename = std::enable_if_t<std::is_same_v<std::decay_t<Probe>, Int>>>
T PopOpt(const Dict<Complex, V>& dict, const Probe& key) {
  Complex converted;
  return ComplexKey(key, converted) ? PopOpt<T>(dict, converted) : T();
}
#endif
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS

template <typename T, typename K, typename V, typename U,
          typename = std::enable_if_t<!OptionalTraits<K>::is_optional>>
T PopOpt(const Dict<K, V>& dict, const std::optional<U>& key) {
  if (!key) return T();
  return PopOpt<T>(dict, *key);
}

template <typename K, typename V>
void Update(const Dict<K, V>& dict, const Dict<K, V>& other) {
  other.ForEach([&](const typename Dict<K, V>::Entry& e) {
    dict.Upsert(e.first, e.second) = e.second;
  });
}

template <typename K, typename V>
void DictClear(const Dict<K, V>& dict) {
  dict.Clear();
}

template <typename K, typename V>
Dict<K, V> DictCopy(const Dict<K, V>& dict) {
  Dict<K, V> result(dict.Mode());
  result.CopyFactoryFrom(dict);
  Update(result, dict);
  return result;
}

template <typename K, typename V, typename F>
Dict<K, V> WithFactory(Dict<K, V> dict, F factory) {
  dict.SetFactory(factory);
  return dict;
}

// dict(d): a plain dict, even if d is a defaultdict or a Counter.
template <typename K, typename V>
Dict<K, V> PlainCopy(const Dict<K, V>& dict) {
  Dict<K, V> result;
  Update(result, dict);
  return result;
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_DICT_METHODS_H_
