// Container length.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_09B_LENGTH_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_09B_LENGTH_H_
#include "01_containers.h"

namespace pyrt {

template <typename T>
int64_t Len(const List<T>& x) {
  return x.size();
}
template <typename T>
int64_t Len(const ValueList<T>& x) {
  return x.size();
}
template <typename K, typename V>
int64_t Len(const Dict<K, V>& x) {
  return x.size();
}
template <typename T>
int64_t Len(const Set<T>& x) {
  return x.size();
}
inline int64_t Len(const Str& x) { return static_cast<int64_t>(x.size()); }
template <typename... Ts>
int64_t Len(const std::tuple<Ts...>&) {
  return static_cast<int64_t>(sizeof...(Ts));
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_09B_LENGTH_H_
