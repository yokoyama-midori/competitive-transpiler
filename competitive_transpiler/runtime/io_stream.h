// Text stream object operations (mode, close, buffer, fileno,
// getvalue, writelines) for file-like objects.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_IO_STREAM_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_IO_STREAM_H_
#include "io.h"

namespace pyrt {

inline Str StreamMode(const TextStream& stream) {
  const auto& ops = RequireTextStream(stream, "mode");
  return ops.mode;
}

inline void StreamClose(const TextStream& stream) {
  const auto& ops = RequireTextStream(stream, "close");
  if (!ops.close) Fatal("AttributeError", "stream has no attribute 'close'");
  ops.close();
}

inline TextStream BindTextStream(TextStream stream, const char* attr) {
  RequireTextStream(stream, attr);
  return stream;
}

inline TextStream StreamBuffer(const TextStream& stream,
                               const TextStream& original) {
  RequireTextStream(stream, "buffer");
  if (stream != original)
    Fatal("AttributeError", "stream has no binary buffer");
  return stream;
}

inline int64_t StreamFileno(const TextStream& stream) {
  const auto& fileno = RequireOpenTextStream(stream, "fileno").fileno;
  if (!fileno) Fatal("UnsupportedOperation", "fileno");
  return fileno();
}

inline void StreamWritelines(const TextStream& stream, const List<Str>& lines) {
  for (const auto& line : lines.vec()) StreamWrite(stream, line);
}

inline Str StreamGetvalue(const TextStream& stream) {
  const auto& getvalue = RequireTextStream(stream, "getvalue").getvalue;
  if (!getvalue) Fatal("AttributeError", "stream has no attribute 'getvalue'");
  return getvalue();
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_IO_STREAM_H_
