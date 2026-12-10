// ---------------------------------------------------------------------------
// Set
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_SET_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_SET_H_
#include "dict.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {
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

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_SET_H_
