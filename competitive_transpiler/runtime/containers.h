// ---------------------------------------------------------------------------
// Containers

// std::vector<bool> cannot hand out references, so List<bool> stores Bool8.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_CONTAINERS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_CONTAINERS_H_
#include "prelude.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

// The container classes themselves live in list.h / dict.h / set.h (selected by
// use); these forward declarations let core files declare overloads for all
// three.
template <typename T>
class List;
template <typename K, typename V>
class Dict;
template <typename T>
class Set;
template <typename T>
class VTuple;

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
struct OptionalTraits {
  static constexpr bool is_optional = false;
};

template <typename T>
struct OptionalTraits<std::optional<T>> {
  static constexpr bool is_optional = true;
  using elem = T;
};

template <typename T>
struct Identity {
  using Type = T;
};

template <typename C>
bool Same(const C& a, const C& b) {
  return a.Id() == b.Id();
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_CONTAINERS_H_
