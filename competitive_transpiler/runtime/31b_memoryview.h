#ifndef COMPETITIVE_TRANSPILER_RUNTIME_31B_MEMORYVIEW_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_31B_MEMORYVIEW_H_
#include "08_index_slice.h"
#include "31_bytes.h"

namespace pyrt {

struct MemoryViewState {
  std::shared_ptr<const Bytes> data;
  int64_t offset = 0;
  int64_t stride = 1;
  int64_t length = 0;
  bool released = false;
};

struct MemoryView {
  std::shared_ptr<MemoryViewState> state = std::make_shared<MemoryViewState>();
};

inline const MemoryViewState& RequireMemoryView(const MemoryView& view) {
  if (view.state->released)
    Fatal("ValueError", "operation forbidden on released memoryview object");
  return *view.state;
}

[[noreturn]] inline void MemoryViewRejectWrite(const MemoryView& view) {
  RequireMemoryView(view);
  Fatal("TypeError", "cannot modify read-only memory");
}

inline MemoryView MakeMemoryView(const Bytes& data) {
  MemoryView out;
  out.state->data = std::make_shared<Bytes>(data);
  out.state->length = static_cast<int64_t>(data.size());
  return out;
}

inline MemoryView MakeMemoryView(const MemoryView& other) {
  MemoryView out;
  *out.state = RequireMemoryView(other);
  return out;
}

inline int64_t MemoryViewLen(const MemoryView& view) {
  return RequireMemoryView(view).length;
}
inline int64_t MemoryViewAt(const MemoryView& view, Idx index) {
  const auto& s = RequireMemoryView(view);
  int64_t i = index;
  if (i < 0) i += s.length;
  if (i < 0 || i >= s.length)
    Fatal("IndexError", "index out of bounds on dimension 1");
  return static_cast<unsigned char>(
      (*s.data)[static_cast<size_t>(s.offset + i * s.stride)]);
}
inline MemoryView MemoryViewSlice(const MemoryView& view,
                                  std::optional<int64_t> lower,
                                  std::optional<int64_t> upper,
                                  std::optional<int64_t> step) {
  const auto& s = RequireMemoryView(view);
  const auto bounds = SliceIndices(s.length, lower, upper, step);
  MemoryView out;
  out.state->data = s.data;
  out.state->length = bounds.length;
  if (bounds.length > 0) out.state->offset = s.offset + bounds.start * s.stride;
  const __int128 stride = static_cast<__int128>(s.stride) * bounds.step;
  out.state->stride = stride > INT64_MAX   ? INT64_MAX
                      : stride < INT64_MIN ? INT64_MIN
                                           : static_cast<int64_t>(stride);
  return out;
}
inline Bytes MemoryViewBytes(const MemoryView& view) {
  const auto& s = RequireMemoryView(view);
  Bytes out;
  out.reserve(static_cast<size_t>(s.length));
  for (int64_t i = 0; i < s.length; ++i)
    out.push_back((*s.data)[static_cast<size_t>(s.offset + i * s.stride)]);
  return out;
}
inline List<Int> MemoryViewList(const MemoryView& view) {
  const auto& s = RequireMemoryView(view);
  List<Int> out;
  out.vec().reserve(static_cast<size_t>(s.length));
  for (int64_t i = 0; i < s.length; ++i)
    out.vec().push_back(MemoryViewAt(view, i));
  return out;
}
inline List<Int> AsList(const MemoryView& view) { return MemoryViewList(view); }
inline void MemoryViewRelease(const MemoryView& view) {
  view.state->released = true;
  view.state->data.reset();
}
inline bool MemoryViewReadonly(const MemoryView& view) {
  RequireMemoryView(view);
  return true;
}
inline int64_t MemoryViewItemSize(const MemoryView& view) {
  RequireMemoryView(view);
  return 1;
}
inline Str MemoryViewFormat(const MemoryView& view) {
  RequireMemoryView(view);
  return "B";
}
inline Str MemoryViewHex(const MemoryView& view) {
  return BytesHex(MemoryViewBytes(view));
}

}  // namespace pyrt
#endif  // COMPETITIVE_TRANSPILER_RUNTIME_31B_MEMORYVIEW_H_
