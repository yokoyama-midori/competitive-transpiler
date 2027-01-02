// ---------------------------------------------------------------------------
// os.read, os.write, os.fstat: the system calls of the same names, as Python's
// os module calls them.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_OS_FD_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_OS_FD_H_
#include <cerrno>
#include <climits>
#include <cstring>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <csignal>
#include "prelude.h"
#include "exception_detail.h"
#include "exceptions.h"
#include "bytes.h"
#include "memoryview.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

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

#ifdef _WIN32
// Raw descriptor operations must not translate CRLF or treat Ctrl-Z as EOF.
// Restore the original mode for text streams sharing this descriptor.
class BinaryFdScope {
 public:
  explicit BinaryFdScope(int fd) : fd_(fd), mode_(::_setmode(fd, _O_BINARY)) {
    if (mode_ == -1) RaiseOSError(errno);
  }
  ~BinaryFdScope() { ::_setmode(fd_, mode_); }
  BinaryFdScope(const BinaryFdScope&) = delete;
  BinaryFdScope& operator=(const BinaryFdScope&) = delete;

 private:
  int fd_;
  int mode_;
};
#endif

// os.read(fd, n): at most n bytes (fewer at the end of a file, or when a pipe
// has less data).
inline Bytes OsRead(Idx fd, Idx n) {
  const int f = FdArg(fd);
  if (n < 0)
    RaiseOSError(EINVAL);  // CPython: OSError [Errno 22] Invalid argument
#ifdef _WIN32
  BinaryFdScope binary(f);
  n = std::min<Idx>(n, INT_MAX);
#endif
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
#ifdef _WIN32
  BinaryFdScope binary(f);
  size = std::min<size_t>(size, INT_MAX);
#else
  static const bool ignore_sigpipe = [] {  // CPython ignores SIGPIPE, so that a
                                           // closed pipe is a BrokenPipeError
    std::signal(SIGPIPE, SIG_IGN);
    return true;
  }();
  (void)ignore_sigpipe;
#endif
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
#ifdef _WIN32
  struct _stat64 st;
  if (::_fstat64(f, &st) < 0) RaiseOSError(errno);
  // The CRT reports bytes waiting in a pipe; CPython reports no file size.
  if ((st.st_mode & _S_IFMT) == _S_IFIFO) return StatResult{0};
#else
  struct stat st;
  if (::fstat(f, &st) < 0) RaiseOSError(errno);
#endif
  return StatResult{static_cast<int64_t>(st.st_size)};
}

inline void OsClose(Idx fd) {
  if (::close(FdArg(fd)) < 0) RaiseOSError(errno);
}

// os.pipe(): (read end, write end)
inline std::tuple<int64_t, int64_t> OsPipe() {
  int fds[2];
#ifdef _WIN32
  if (::_pipe(fds, 65536, _O_BINARY | _O_NOINHERIT) < 0) RaiseOSError(errno);
#else
  if (::pipe(fds) < 0) RaiseOSError(errno);
#endif
  return {fds[0], fds[1]};
}

// os.remove(path), os.unlink(path)
inline void OsRemove(const Str& path) {
#ifdef _WIN32
  if (DeleteFileA(path.c_str())) return;
  DWORD code = GetLastError();
  char buffer[1024];
  DWORD size =
      FormatMessageA(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS,
                     nullptr, code, 0, buffer, sizeof buffer, nullptr);
  while (size && (buffer[size - 1] == '\r' || buffer[size - 1] == '\n' ||
                  buffer[size - 1] == '.'))
    --size;
  const bool missing =
      code == ERROR_FILE_NOT_FOUND || code == ERROR_PATH_NOT_FOUND;
  const bool denied =
      code == ERROR_ACCESS_DENIED || code == ERROR_SHARING_VIOLATION;
  const char* type = missing  ? "FileNotFoundError"
                     : denied ? "PermissionError"
                              : "OSError";
  const Str message(buffer, size);
  PyException e(type, {PolyValue(static_cast<int64_t>(missing  ? ENOENT
                                                      : denied ? EACCES
                                                               : EINVAL)),
                       PolyValue(message)});
  e.text =
      "[WinError " + std::to_string(code) + "] " + message + ": " + Repr(path);
  e.has_text = true;
  throw e;
#else
  if (::unlink(path.c_str()) < 0) RaiseOSError(errno, &path);
#endif
}

// os.getcwd()
inline Str OsGetcwd() {
  char buffer[4096];
  if (::getcwd(buffer, sizeof buffer) == nullptr) RaiseOSError(errno);
  return Str(buffer);
}

// os.path.getsize(path)
inline int64_t PathGetsize(const Str& path) {
#ifdef _WIN32
  struct _stat64 st;
  if (::_stat64(path.c_str(), &st) < 0) RaiseOSError(errno, &path);
#else
  struct stat st;
  if (::stat(path.c_str(), &st) < 0) RaiseOSError(errno, &path);
#endif
  return static_cast<int64_t>(st.st_size);
}

// os.path.join(a, *paths): an absolute part replaces what came before it; a
// separator is added only when it is missing.
inline void PathJoinPart(Str& result, const Str& part) {
#ifdef _WIN32
  auto separator = [](char ch) { return ch == '/' || ch == '\\'; };
  auto drive = [](const Str& s) -> size_t {
    if (s.size() > 1 && s[1] == ':') return 2;
    if (s.size() < 2 || s.find_first_not_of("/\\") < 2) return 0;
    size_t server = s.find_first_of("/\\", 2);
    if (server == Str::npos) return s.size();
    size_t share = s.find_first_of("/\\", server + 1);
    return share == Str::npos ? s.size() : share;
  };
  size_t old_drive = drive(result), new_drive = drive(part);
  if (new_drive < part.size() && separator(part[new_drive])) {
    result = new_drive ? part : result.substr(0, old_drive) + part;
    return;
  }
  if (new_drive) {
    if (old_drive != new_drive ||
        _strnicmp(result.c_str(), part.c_str(), new_drive) != 0) {
      result = part;
      return;
    }
    result.replace(0, old_drive, part, 0, new_drive);
  }
  if (!result.empty() && !separator(result.back()) &&
      (result.size() > old_drive || (old_drive > 2 && part.size() > new_drive)))
    result += '\\';
  result.append(part, new_drive, Str::npos);
#else
  if (!part.empty() && part[0] == '/') {
    result = part;
  } else if (result.empty() || result.back() == '/') {
    result += part;
  } else {
    result += '/';
    result += part;
  }
#endif
}

template <typename... Parts>
Str PathJoin(const Str& first, const Parts&... parts) {
  Str result = first;
  (PathJoinPart(result, parts), ...);
  return result;
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_OS_FD_H_
