// ---------------------------------------------------------------------------
// os.read, os.write, os.fstat: the system calls of the same names, as Python's
// os module calls them.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_38_OS_FD_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_38_OS_FD_H_
#include "00_prelude.h"
#include "32_exceptions.h"
#include "31_bytes.h"
#include "31b_memoryview.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

struct StatResult {
  int64_t st_size;  // the only attribute that is supported
};

// An OSError (or its subclass for the errno) like CPython's: str(e) is "[Errno
// 9] Bad file descriptor", or "[Errno 2] No such file or directory: 'name'"
// when the call had a file name.
[[noreturn]] inline void RaiseOSError(int err,
                                      const std::string* filename = nullptr) {
  const char* type = "OSError";
  switch (err) {
    case ENOENT:
      type = "FileNotFoundError";
      break;
    case EACCES:
    case EPERM:
      type = "PermissionError";
      break;
    case EEXIST:
      type = "FileExistsError";
      break;
    case EISDIR:
      type = "IsADirectoryError";
      break;
    case ENOTDIR:
      type = "NotADirectoryError";
      break;
    case EPIPE:
      type = "BrokenPipeError";
      break;
    case EINTR:
      type = "InterruptedError";
      break;
    default:
      break;
  }
  const std::string message = std::strerror(err);
  PyException e(
      type, {PolyValue(static_cast<int64_t>(err)), PolyValue(Str(message))});
  e.text = "[Errno " + std::to_string(err) + "] " + message +
           (filename != nullptr ? ": " + Repr(*filename) : std::string());
  e.has_text = true;
  throw e;
}

// A file descriptor is a C int: a Python int outside that range is an
// OverflowError, as in CPython.
inline int FdArg(Idx fd) {
  if (fd < INT_MIN || fd > INT_MAX)
    Fatal("OverflowError", "Python int too large to convert to C int");
  return static_cast<int>(fd);
}

// os.read(fd, n): at most n bytes (fewer at the end of a file, or when a pipe
// has less data).
inline Bytes OsRead(Idx fd, Idx n) {
  const int f = FdArg(fd);
  if (n < 0)
    RaiseOSError(EINVAL);  // CPython: OSError [Errno 22] Invalid argument
  std::unique_ptr<char[]> buffer(
      new (std::nothrow) char[static_cast<size_t>(n) +
                              1]);  // not cleared, like malloc
  if (!buffer) Fatal("MemoryError", "");
  ssize_t r;
  do {
    r = ::read(f, buffer.get(), static_cast<size_t>(n));
  } while (r < 0 && errno == EINTR);  // a signal interrupted the call: try
                                      // again, as CPython does (PEP 475)
  if (r < 0) RaiseOSError(errno);
  return Bytes(std::string(buffer.get(), static_cast<size_t>(r)));
}

// os.write(fd, data): the number of bytes that were written (not necessarily
// all of them).
inline int64_t OsWriteBuffer(Idx fd, const char* data, size_t size) {
  const int f = FdArg(fd);
  static const bool ignore_sigpipe = [] {  // CPython ignores SIGPIPE, so that a
                                           // closed pipe is a BrokenPipeError
    std::signal(SIGPIPE, SIG_IGN);
    return true;
  }();
  (void)ignore_sigpipe;
  ssize_t w;
  do {
    w = ::write(f, data, size);
  } while (w < 0 && errno == EINTR);
  if (w < 0) RaiseOSError(errno);
  return static_cast<int64_t>(w);
}

inline int64_t OsWrite(Idx fd, const Bytes& data) {
  return OsWriteBuffer(fd, data.data(), data.size());
}

inline int64_t OsWrite(Idx fd, const MemoryView& view) {
  const auto& s = RequireMemoryView(view);
  if (s.length != 1 && s.stride != 1)
    Fatal("BufferError", "memoryview: underlying buffer is not C-contiguous");
  return OsWriteBuffer(fd, s.data->data() + s.offset,
                       static_cast<size_t>(s.length));
}

inline StatResult OsFstat(Idx fd) {
  const int f = FdArg(fd);
  struct stat st;
  if (::fstat(f, &st) < 0) RaiseOSError(errno);
  return StatResult{static_cast<int64_t>(st.st_size)};
}

inline void OsClose(Idx fd) {
  if (::close(FdArg(fd)) < 0) RaiseOSError(errno);
}

// os.pipe(): (read end, write end)
inline std::tuple<int64_t, int64_t> OsPipe() {
  int fds[2];
  if (::pipe(fds) < 0) RaiseOSError(errno);
  return {fds[0], fds[1]};
}

// os.remove(path), os.unlink(path)
inline void OsRemove(const Str& path) {
  if (::unlink(path.c_str()) < 0) RaiseOSError(errno, &path);
}

// os.getcwd()
inline Str OsGetcwd() {
  char buffer[4096];
  if (::getcwd(buffer, sizeof buffer) == nullptr) RaiseOSError(errno);
  return Str(buffer);
}

// os.path.getsize(path)
inline int64_t PathGetsize(const Str& path) {
  struct stat st;
  if (::stat(path.c_str(), &st) < 0) RaiseOSError(errno, &path);
  return static_cast<int64_t>(st.st_size);
}

// os.path.join(a, *paths): an absolute part replaces what came before it; a
// separator is added only when it is missing.
inline void PathJoinPart(Str& result, const Str& part) {
  if (!part.empty() && part[0] == '/') {
    result = part;
  } else if (result.empty() || result.back() == '/') {
    result += part;
  } else {
    result += '/';
    result += part;
  }
}

template <typename... Parts>
Str PathJoin(const Str& first, const Parts&... parts) {
  Str result = first;
  (PathJoinPart(result, parts), ...);
  return result;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_38_OS_FD_H_
