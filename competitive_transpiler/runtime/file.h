// ---------------------------------------------------------------------------
// Text files: open(path, mode), the methods of a file object, print(...,
// file=f).
//
// A file opened for reading is loaded at its first read, with CPython's
// universal newlines ("\r\n" and "\r" become
// "\n"). A write goes straight to the file with write(2), so nothing is lost
// when the program ends with _Exit. Strings are byte strings here (as
// everywhere in this runtime), so read(n) counts bytes.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_FILE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_FILE_H_
#include <cerrno>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include "prelude.h"
#include "os_fd.h"
#include "exceptions.h"
#include "io.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

struct FileObj {
  int fd = -1;
  bool readable = false;
  bool writable = false;
  bool closed = false;
  bool loaded = false;
  Str name;
  Str mode;
  Str data;  // the contents of a file opened for reading, after the newline
             // translation
  size_t pos = 0;
  ~FileObj() {
    if (fd >= 0) ::close(fd);
  }
};
using File = std::shared_ptr<FileObj>;

// open(path, mode): mode is one of r, w, a, x, optionally followed by t.
inline File OpenFile(const Str& path, const Str& mode) {
#ifdef _WIN32
  // FileForRead handles universal newlines itself. Do not translate twice.
  int flags =
      _O_NOINHERIT | (mode == "r" || mode == "rt" ? _O_BINARY : _O_TEXT);
#else
  int flags = O_CLOEXEC;
#endif
  auto file = std::make_shared<FileObj>();
  switch (mode.empty() ? '?' : mode[0]) {
    case 'r':
      flags |= O_RDONLY;
      file->readable = true;
      break;
    case 'w':
      flags |= O_WRONLY | O_CREAT | O_TRUNC;
      file->writable = true;
      break;
    case 'a':
      flags |= O_WRONLY | O_CREAT | O_APPEND;
      file->writable = true;
      break;
    case 'x':
      flags |= O_WRONLY | O_CREAT | O_EXCL;
      file->writable = true;
      break;
    default:
      Fatal("ValueError", "invalid mode: " + Repr(mode));
  }
  int fd;
  do {
    fd = ::open(path.c_str(), flags, 0666);
  } while (fd < 0 && errno == EINTR);
  if (fd < 0) RaiseOSError(errno, &path);
  struct stat st;
  if (::fstat(fd, &st) == 0 && S_ISDIR(st.st_mode)) {
    ::close(fd);
    RaiseOSError(EISDIR, &path);
  }
  file->fd = fd;
  file->name = path;
  file->mode = mode;
  return file;
}

// open(fd, mode): wrap an already-open descriptor (0, 1 and 2 are the standard
// streams). Like the path version, the mode is r, w, a or x, optionally
// followed by t.
inline File OpenFile(int64_t fd, const Str& mode) {
  auto file = std::make_shared<FileObj>();
  switch (mode.empty() ? 'r' : mode[0]) {
    case 'r':
      file->readable = true;
      break;
    case 'w':
    case 'a':
      file->writable = true;
      break;
    case 'x':
      Fatal("FileExistsError", "file already exists");
    default:
      Fatal("ValueError", "invalid mode: " + Repr(mode));
  }
  file->fd = static_cast<int>(fd);
  file->mode = mode;
  return file;
}

inline int64_t FileFileno(const File& f) {
  if (f->closed) Fatal("ValueError", "I/O operation on closed file");
  return f->fd;
}

[[noreturn]] inline void FileClosedError() {
  Fatal("ValueError", "I/O operation on closed file.");
}

inline FileObj& FileForRead(const File& f) {
  if (f->closed) FileClosedError();
  if (!f->readable) Fatal("OSError", "not readable");
  if (!f->loaded) {
    Str raw;
    char buffer[65536];
    for (;;) {
      ssize_t n = ::read(f->fd, buffer, sizeof buffer);
      if (n < 0) {
        if (errno == EINTR) continue;
        RaiseOSError(errno);
      }
      if (n == 0) break;
      raw.append(buffer, static_cast<size_t>(n));
    }
    f->data.reserve(raw.size());
    for (size_t i = 0; i < raw.size(); ++i) {
      if (raw[i] == '\r') {
        f->data.push_back('\n');
        if (i + 1 < raw.size() && raw[i + 1] == '\n') ++i;
      } else {
        f->data.push_back(raw[i]);
      }
    }
    f->loaded = true;
  }
  return *f;
}

// f.read(size=-1)
inline Str FileRead(const File& f, std::optional<int64_t> size = std::nullopt) {
  FileObj& o = FileForRead(f);
  size_t take = o.data.size() - o.pos;
  if (size.has_value() && *size >= 0 && static_cast<size_t>(*size) < take)
    take = static_cast<size_t>(*size);
  Str out = o.data.substr(o.pos, take);
  o.pos += take;
  return out;
}

// f.readline(size=-1): the line with its "\n"; "" at the end of the file.
inline Str FileReadline(const File& f,
                        std::optional<int64_t> size = std::nullopt) {
  FileObj& o = FileForRead(f);
  size_t end = o.data.find('\n', o.pos);
  size_t take = (end == Str::npos ? o.data.size() : end + 1) - o.pos;
  if (size.has_value() && *size >= 0 && static_cast<size_t>(*size) < take)
    take = static_cast<size_t>(*size);
  Str out = o.data.substr(o.pos, take);
  o.pos += take;
  return out;
}

// f.readlines(hint=-1), and iterating over f (the rest of the lines)
inline List<Str> FileReadlines(const File& f,
                               std::optional<int64_t> hint = std::nullopt) {
  List<Str> lines;
  int64_t total = 0;
  for (;;) {
    Str line = FileReadline(f);
    if (line.empty()) break;
    total += static_cast<int64_t>(line.size());
    lines.vec().push_back(std::move(line));
    if (hint.value_or(0) > 0 && total > *hint) break;
  }
  return lines;
}

inline List<Str> AsList(const File& f) { return FileReadlines(f); }

// f.write(s): the number of characters written
inline int64_t FileWrite(const File& f, const Str& s) {
  if (f->closed) FileClosedError();
  if (!f->writable) Fatal("OSError", "not writable");
  size_t done = 0;
  while (done < s.size()) {
    ssize_t n = ::write(f->fd, s.data() + done, s.size() - done);
    if (n < 0) {
      if (errno == EINTR) continue;
      RaiseOSError(errno);
    }
    done += static_cast<size_t>(n);
  }
  return static_cast<int64_t>(s.size());
}

// f.writelines(lines)
inline void FileWritelines(const File& f, const List<Str>& lines) {
  for (const Str& line : lines.vec()) FileWrite(f, line);
}

// f.close(): closing twice is allowed
inline void FileClose(const File& f) {
  if (f->closed) return;
  f->closed = true;
  if (f->fd >= 0) ::close(f->fd);
  f->fd = -1;
}

// f.flush(): writes are not buffered
inline void FileFlush(const File& f) {
  if (f->closed) FileClosedError();
}

inline bool Truth(const File& file) { return bool(file); }

inline const void* TextStreamIdentity(const File& file) { return file.get(); }

inline TextStream TextStreamOf(const File& file) {
  return std::make_shared<TextStreamOps>(TextStreamOps{
      [file](StreamSize size) { return FileRead(file, size); },
      [file](StreamSize size) { return FileReadline(file, size); },
      [file](const Str& text) { return FileWrite(file, text); },
      [file] { FileFlush(file); },
      {},
      TextStreamIdentity(file),
      [file] { return FileFileno(file); },
      [file] { FileClose(file); },
      [file] { return file->closed; }});
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_FILE_H_
