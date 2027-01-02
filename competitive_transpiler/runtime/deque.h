// ---------------------------------------------------------------------------
// collections.deque
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_DEQUE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_DEQUE_H_
#include <deque>
#include "prelude.h"
#include "index_slice.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

template <typename T>
class Deque {
 public:
  using Slot = typename Storage<T>::Type;

  Deque() : impl_(std::make_shared<Impl>()) {}
  explicit Deque(Idx maxlen) : impl_(std::make_shared<Impl>()) {
    impl_->maxlen = maxlen;
  }

  int64_t size() const { return static_cast<int64_t>(impl_->items.size()); }
  std::deque<Slot>& vec() const { return impl_->items; }
  int64_t maxlen() const { return impl_->maxlen; }
  const void* Id() const { return impl_.get(); }

 private:
  struct Impl {
    std::deque<Slot> items;
    int64_t maxlen = -1;  // -1: unbounded
  };
  std::shared_ptr<Impl> impl_;
};

template <typename T>
int64_t DequeLen(const Deque<T>& d) {
  return d.size();
}

template <typename T>
bool Truth(const Deque<T>& d) {
  return d.size() != 0;
}

template <typename T>
typename Deque<T>::Slot& DequeAt(const Deque<T>& d, Idx i) {
  return d.vec()[static_cast<size_t>(
      NormalizeIndex(i, d.size(), "deque index out of range"))];
}

template <typename T>
typename Deque<T>::Slot& DequeAtStore(const Deque<T>& d, Idx i) {
  return DequeAt(d, i);
}

template <typename T, typename U>
void DequeAppend(const Deque<T>& d, const U& x) {
  if (d.maxlen() == 0) return;
  d.vec().push_back(x);
  if (d.maxlen() > 0 && d.size() > d.maxlen()) d.vec().pop_front();
}

template <typename T, typename U>
void AppendLeft(const Deque<T>& d, const U& x) {
  if (d.maxlen() == 0) return;
  d.vec().push_front(x);
  if (d.maxlen() > 0 && d.size() > d.maxlen()) d.vec().pop_back();
}

template <typename T>
typename Deque<T>::Slot DequePop(const Deque<T>& d) {
  if (d.vec().empty()) Fatal("IndexError", "pop from an empty deque");
  auto value = d.vec().back();
  d.vec().pop_back();
  return value;
}

template <typename T>
typename Deque<T>::Slot PopLeft(const Deque<T>& d) {
  if (d.vec().empty()) Fatal("IndexError", "pop from an empty deque");
  auto value = d.vec().front();
  d.vec().pop_front();
  return value;
}

template <typename T, typename U>
void DequeExtend(const Deque<T>& d, const List<U>& list) {
  std::vector<typename List<U>::Slot> items =
      list.vec();  // d.extend(d) is allowed
  for (const auto& x : items) DequeAppend(d, x);
}

template <typename T, typename U>
void ExtendLeft(const Deque<T>& d, const List<U>& list) {
  std::vector<typename List<U>::Slot> items = list.vec();
  for (const auto& x : items) AppendLeft(d, x);
}

template <typename T>
void DequeClear(const Deque<T>& d) {
  d.vec().clear();
}

template <typename T>
void DequeReverse(const Deque<T>& d) {
  std::reverse(d.vec().begin(), d.vec().end());
}

template <typename T>
Deque<T> DequeCopy(const Deque<T>& d) {
  Deque<T> result(d.maxlen());
  result.vec() = d.vec();
  return result;
}

// d.rotate(n): n steps to the right (negative: to the left).
template <typename T>
void Rotate(const Deque<T>& d, Idx n) {
  const int64_t size = d.size();
  if (size == 0) return;
  int64_t k = n % size;
  if (k < 0) k += size;
  if (k == 0) return;
  std::rotate(d.vec().begin(), d.vec().begin() + (size - k), d.vec().end());
}

template <typename T, typename U>
int64_t DequeCount(const Deque<T>& d, const U& x) {
  int64_t count = 0;
  for (const auto& item : d.vec()) {
    if (item == x) ++count;
  }
  return count;
}

template <typename T, typename U>
int64_t Index(const Deque<T>& d, const U& x) {
  for (size_t i = 0; i < d.vec().size(); ++i) {
    if (d.vec()[i] == x) return static_cast<int64_t>(i);
  }
  Fatal("ValueError", Repr(x) + " is not in deque");
}

template <typename T, typename U>
void DequeRemove(const Deque<T>& d, const U& x) {
  for (auto it = d.vec().begin(); it != d.vec().end(); ++it) {
    if (*it == x) {
      d.vec().erase(it);
      return;
    }
  }
  Fatal("ValueError", Repr(x) + " is not in deque");
}

template <typename T, typename U>
void DequeInsert(const Deque<T>& d, Idx index, const U& x) {
  if (d.maxlen() >= 0 && d.size() >= d.maxlen()) {
    Fatal("IndexError", "deque already at its maximum size");
  }
  const int64_t size = d.size();
  if (index < 0) index = std::max<int64_t>(0, index + size);
  if (index > size) index = size;
  d.vec().insert(d.vec().begin() + index, x);
}

template <typename T>
bool operator==(const Deque<T>& a, const Deque<T>& b) {
  return a.vec() == b.vec();
}
template <typename T>
bool operator!=(const Deque<T>& a, const Deque<T>& b) {
  return !(a.vec() == b.vec());
}
template <typename T>
bool operator<(const Deque<T>& a, const Deque<T>& b) {
  return a.vec() < b.vec();
}
template <typename T>
bool operator<=(const Deque<T>& a, const Deque<T>& b) {
  return !(b.vec() < a.vec());
}
template <typename T>
bool operator>(const Deque<T>& a, const Deque<T>& b) {
  return b.vec() < a.vec();
}
template <typename T>
bool operator>=(const Deque<T>& a, const Deque<T>& b) {
  return !(a.vec() < b.vec());
}

template <typename T, typename U>
bool DequeIn(const U& x, const Deque<T>& d) {
  for (const auto& item : d.vec()) {
    if (item == x) return true;
  }
  return false;
}

template <typename T>
List<T> AsList(const Deque<T>& d) {
  List<T> result;
  result.vec().assign(d.vec().begin(), d.vec().end());
  return result;
}

template <typename T, typename U>
Deque<T> DequeFrom(const List<U>& list, Idx maxlen) {
  Deque<T> d(maxlen);
  for (const auto& x : list.vec()) DequeAppend(d, x);
  return d;
}

template <typename T>
std::string Repr(const Deque<T>& d) {
  std::string out = "deque([";
  bool first = true;
  for (const auto& item : d.vec()) {
    if (!first) out += ", ";
    first = false;
    out += Repr(item);
  }
  out += "]";
  if (d.maxlen() >= 0) out += ", maxlen=" + std::to_string(d.maxlen());
  return out + ")";
}

template <typename T>
std::string ToStr(const Deque<T>& d) {
  return Repr(d);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_DEQUE_H_
