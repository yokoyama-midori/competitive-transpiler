// Container length.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_LENGTH_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_LENGTH_H_
#include "containers.h"

namespace rt {

template <typename T>
int64_t ListLen(const List<T>& x) {
  return x.size();
}
template <typename K, typename V>
int64_t DictLen(const Dict<K, V>& x) {
  return x.size();
}
template <typename T>
int64_t SetLen(const Set<T>& x) {
  return x.size();
}
inline int64_t StrLen(const Str& x) { return static_cast<int64_t>(x.size()); }
template <typename... Ts>
int64_t TupleLen(const std::tuple<Ts...>&) {
  return static_cast<int64_t>(sizeof...(Ts));
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_LENGTH_H_
