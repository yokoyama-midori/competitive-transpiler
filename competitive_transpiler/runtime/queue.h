// ---------------------------------------------------------------------------
// queue.Queue, LifoQueue, PriorityQueue and SimpleQueue, for programs without
// threads. A reference type (copying it copies the handle). Kind 0 is first in
// first out (a deque), 1 last in first out (a deque used as a stack), 2
// smallest first (a heapq list). An operation that would wait for another
// thread (get on an empty queue, put on a full queue, join with unfinished
// tasks) has nothing to wait for here, so it raises an error instead of
// hanging.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_QUEUE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_QUEUE_H_
#include "prelude.h"
#include "length.h"
#include "exceptions.h"
#include "deque.h"
#include "heapq_bisect.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

template <typename T, int Kind>
class BasicQueue {
 public:
  using Items = std::conditional_t<Kind == 2, List<T>, Deque<T>>;

  BasicQueue() : impl_(std::make_shared<Impl>()) {}
  explicit BasicQueue(Idx maxsize) : impl_(std::make_shared<Impl>()) {
    impl_->maxsize = maxsize;
  }

  int64_t Qsize() const {
    if constexpr (Kind == 2) {
      return ListLen(impl_->items);
    } else {
      return DequeLen(impl_->items);
    }
  }
  bool Empty() const { return Qsize() == 0; }
  bool Full() const { return impl_->maxsize > 0 && Qsize() >= impl_->maxsize; }
  int64_t Maxsize() const { return impl_->maxsize; }

  template <typename U>
  void Put(const U& x) {
    if (Full())
      Fatal("RuntimeError",
            "queue.Queue.put would wait forever: the queue is full and nothing "
            "can take an item");
    if constexpr (Kind == 2) {
      HeapPush(impl_->items, x);
    } else {
      DequeAppend(impl_->items, x);
    }
    ++impl_->unfinished;
  }

  auto Get() {
    if (Empty())
      Fatal("RuntimeError",
            "queue.Queue.get would wait forever: the queue is empty and "
            "nothing can add an item");
    if constexpr (Kind == 0) {
      return PopLeft(impl_->items);
    } else if constexpr (Kind == 1) {
      return DequePop(impl_->items);
    } else {
      return HeapPop(impl_->items);
    }
  }

  void TaskDone() {
    if (impl_->unfinished <= 0)
      Fatal("ValueError", "task_done() called too many times");
    --impl_->unfinished;
  }
  void Join() const {
    if (impl_->unfinished > 0)
      Fatal("RuntimeError",
            "queue.Queue.join would wait forever: there are unfinished tasks");
  }

 private:
  struct Impl {
    Items items;
    int64_t maxsize = 0;
    int64_t unfinished = 0;
  };
  std::shared_ptr<Impl> impl_;
};

template <typename T, int Kind>
inline bool Truth(const BasicQueue<T, Kind>&) {
  return true;  // an object without __bool__ and __len__
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_QUEUE_H_
