// Container membership.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_MEMBERSHIP_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_MEMBERSHIP_H_
#include "comparison.h"

namespace rt {

// `x in container`
template <typename T, typename U>
bool ListIn(const U& x, const List<T>& list) {
  for (const auto& v : list.vec()) {
    if (v == x) return true;
  }
  return false;
}
inline bool StrIn(const Str& x, const Str& s) {
  return s.find(x) != std::string::npos;
}
template <typename K, typename V>
bool DictIn(const typename Identity<K>::Type& key, const Dict<K, V>& dict) {
  return dict.Find(key) != nullptr;
}
template <typename T>
bool SetIn(const typename Identity<T>::Type& value, const Set<T>& set) {
  return set.Contains(value);
}
template <typename K, typename V, typename = std::enable_if_t<IsInt<K>>>
bool DictIn(double key, const Dict<K, V>& dict) {
  K converted;
  return IntegralFloatKey(key, converted) && dict.Find(converted) != nullptr;
}
template <typename T, typename = std::enable_if_t<IsInt<T>>>
bool SetIn(double value, const Set<T>& set) {
  T converted;
  return IntegralFloatKey(value, converted) && set.Contains(converted);
}
template <typename K, typename V, typename U,
          typename = std::enable_if_t<!OptionalTraits<K>::is_optional>>
bool DictIn(const std::optional<U>& key, const Dict<K, V>& dict) {
  return key && DictIn(*key, dict);
}
template <typename T, typename U,
          typename = std::enable_if_t<!OptionalTraits<T>::is_optional>>
bool SetIn(const std::optional<U>& value, const Set<T>& set) {
  return value && SetIn(*value, set);
}
// `x in (a, b, c)`: the elements of a tuple used this way have the same type.
template <typename U, typename... Ts>
bool TupleIn(const U& x, const std::tuple<Ts...>& tuple) {
  return std::apply([&](const auto&... v) { return ((v == x) || ...); }, tuple);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_MEMBERSHIP_H_
