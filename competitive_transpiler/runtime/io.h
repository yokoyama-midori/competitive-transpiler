// ---------------------------------------------------------------------------
// Input and output
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_IO_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_IO_H_
#include <cerrno>
#include <cstring>
#include <fcntl.h>
#include <functional>
#include <string_view>
#include <unistd.h>
#include "prelude.h"
#include "to_str.h"
#include "list.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

using StreamSize = std::optional<int64_t>;

struct TextStreamOps {
  std::function<Str(StreamSize)> read;
  std::function<Str(StreamSize)> readline;
  std::function<int64_t(const Str&)> write;
  std::function<void()> flush;
  std::function<Str()> getvalue = {};
  const void* identity = nullptr;
  std::function<int64_t()> fileno = {};
  std::function<void()> close = {};
  std::function<bool()> closed = {};
  bool standard = false;
  Str mode = "r";
};

using TextStream = std::shared_ptr<const TextStreamOps>;

// A view of a line read from a stream. The bytes are kept alive by shared
// ownership of the string they belong to, so copies and moves are safe and
// views that point into the same block share its storage.
class LineView {
 public:
  LineView() = default;
  explicit LineView(Str line)
      : owner_(std::make_shared<const Str>(std::move(line))),
        length_(owner_->size()) {}

  std::string_view view() const {
    if (!owner_) return {};
    return std::string_view(owner_->data() + offset_, length_);
  }

  // The first length bytes of this view. A length past the end is clamped.
  LineView Prefix(size_t length) const {
    return LineView(owner_, offset_, std::min(length, length_));
  }

 private:
  friend struct StdinBuffer;

  LineView(std::shared_ptr<const Str> owner, size_t offset, size_t length)
      : owner_(std::move(owner)), offset_(offset), length_(length) {}

  std::shared_ptr<const Str> owner_;
  size_t offset_ = 0;
  size_t length_ = 0;
};

// Buffered input of the original standard input. Blocks come from the
// descriptor directly, so a read returns as soon as the operating system has
// some bytes instead of waiting for a whole block. All reads of the original
// standard input share this state. On Windows the descriptor is binary so raw
// reads preserve CRLF and Ctrl-Z; text reads translate universal newlines.
struct StdinBuffer {
  static constexpr size_t kBlockSize = 1 << 16;

  std::shared_ptr<Str> block;
  size_t pos = 0;

  bool Ensure() {
    if (block && pos < block->size()) return true;
#ifdef _WIN32
    if (!block) ::_setmode(0, _O_BINARY);
#endif
    // A suspended iterator may still hold a line from the previous block.
    if (block.use_count() != 1) block = std::make_shared<Str>();
    block->resize(kBlockSize);
    ssize_t n;
    do {
      n = ::read(0, block->data(), block->size());
    } while (n < 0 && errno == EINTR);
    block->resize(n > 0 ? static_cast<size_t>(n) : 0);
    pos = 0;
    return n > 0;
  }

  static size_t Limit(StreamSize size) {
    return size && *size >= 0 ? static_cast<size_t>(*size)
                              : std::numeric_limits<size_t>::max();
  }

  // Translate only text reads. A CRLF pair may straddle two blocks, even
  // when the caller requested only one more character.
#ifdef _WIN32
  bool TranslateCr(Str& out, const char* begin, size_t count) {
    const char* cr = static_cast<const char*>(std::memchr(begin, '\r', count));
    if (!cr) return false;
    out.append(begin, cr - begin);
    out.push_back('\n');
    pos += cr - begin + 1;
    if (Ensure() && (*block)[pos] == '\n') ++pos;
    return true;
  }
#endif

  Str Read(StreamSize size, [[maybe_unused]] bool binary = false) {
    const size_t limit = Limit(size);
    Str result;
    while (result.size() < limit && Ensure()) {
      const size_t take = std::min(block->size() - pos, limit - result.size());
#ifdef _WIN32
      if (!binary && TranslateCr(result, block->data() + pos, take)) continue;
#endif
      result.append(block->data() + pos, take);
      pos += take;
    }
    return result;
  }

  LineView ReadLine(StreamSize size, [[maybe_unused]] bool binary = false) {
    const size_t limit = Limit(size);
    Str result;
    while (result.size() < limit && Ensure()) {
      const size_t capacity =
          std::min(block->size() - pos, limit - result.size());
      const char* begin = block->data() + pos;
      const char* newline =
          static_cast<const char*>(std::memchr(begin, '\n', capacity));
      size_t take = capacity;
      if (newline) take = static_cast<size_t>(newline - begin) + 1;
#ifdef _WIN32
      if (!binary && TranslateCr(result, begin, take)) break;
#endif
      pos += take;
      if (result.empty() && (newline || take == limit))
        return LineView(block, pos - take, take);
      result.append(begin, take);
      if (newline) break;
    }
    if (result.empty()) return {};
    return LineView(std::move(result));
  }
};

inline StdinBuffer& OriginalStdinBuffer() {
  static StdinBuffer buffer;
  return buffer;
}

inline bool Truth(const TextStream& stream) { return bool(stream); }

inline const TextStream& OriginalStdin() {
  static const auto stream = [] {
    auto closed = std::make_shared<bool>(false);
    return TextStream(std::make_shared<TextStreamOps>(TextStreamOps{
        [](StreamSize size) { return OriginalStdinBuffer().Read(size); },
        [](StreamSize size) {
          const auto line = OriginalStdinBuffer().ReadLine(size);
          const auto view = line.view();
          return view.empty() ? Str() : Str(view);
        },
        {},
        [] {},
        {},
        nullptr,
        [] { return int64_t{0}; },
        [closed] {
          if (!*closed) {
            *closed = true;
            ::close(0);
          }
        },
        [closed] { return *closed; },
        true}));
  }();
  return stream;
}

// sys.stdin.buffer reads the original standard input without newline
// translation, including CRLF bytes and Ctrl-Z on Windows.
inline const TextStream& OriginalStdinBufferStream() {
  static const TextStream stream = [] {
    auto ops = std::make_shared<TextStreamOps>(*OriginalStdin());
    ops->read = [](StreamSize size) {
      return OriginalStdinBuffer().Read(size, true);
    };
    ops->readline = [](StreamSize size) {
      return Str(OriginalStdinBuffer().ReadLine(size, true).view());
    };
    ops->mode = "rb";
    return ops;
  }();
  return stream;
}

inline TextStream OriginalOutput(FILE* file) {
  auto closed = std::make_shared<bool>(false);
  auto ops = std::make_shared<TextStreamOps>(
      TextStreamOps{{},
                    {},
                    [file](const Str& text) {
                      if (file == stderr) std::fflush(stdout);
                      std::fwrite(text.data(), 1, text.size(), file);
                      return static_cast<int64_t>(text.size());
                    },
                    [file] { std::fflush(file); },
                    {},
                    nullptr,
                    [file] { return static_cast<int64_t>(::fileno(file)); },
                    [file, closed] {
                      if (!*closed) {
                        std::fflush(file);
                        *closed = true;
                        ::close(::fileno(file));
                      }
                    },
                    [closed] { return *closed; },
                    true});
  ops->mode = "w";
  return ops;
}

inline const TextStream& OriginalStdout() {
  static const auto stream = OriginalOutput(stdout);
  return stream;
}

inline const TextStream& OriginalStderr() {
  static const auto stream = OriginalOutput(stderr);
  return stream;
}

inline TextStream& Stdin() {
  static auto stream = OriginalStdin();
  return stream;
}

inline TextStream& Stdout() {
  static auto stream = OriginalStdout();
  return stream;
}

inline const void* TextStreamIdentity(const TextStream& stream) {
  return stream && stream->identity ? stream->identity : stream.get();
}

inline const void* TextStreamIdentity(NoneType) { return nullptr; }

template <typename T>
const void* TextStreamIdentity(const std::optional<T>& stream) {
  return stream ? TextStreamIdentity(*stream) : nullptr;
}

inline TextStream TextStreamOf(const TextStream& stream) { return stream; }
inline TextStream TextStreamOf(NoneType) { return nullptr; }

inline TextStream MakeTextStream(std::function<Str(StreamSize)> read,
                                 std::function<Str(StreamSize)> readline,
                                 std::function<int64_t(const Str&)> write,
                                 std::function<void()> flush,
                                 const void* identity = nullptr) {
  auto ops = std::make_shared<TextStreamOps>();
  ops->read = std::move(read);
  ops->readline = std::move(readline);
  ops->write = std::move(write);
  ops->flush = std::move(flush);
  ops->identity = identity;
  ops->mode = ops->write ? "w" : "r";
  return TextStream(ops);
}

inline TextStream PrintStream(TextStream stream) {
  return stream ? stream : Stdout();
}

template <typename T>
TextStream TextStreamOf(const std::optional<T>& stream) {
  return stream ? TextStreamOf(*stream) : nullptr;
}

inline const TextStreamOps& RequireTextStream(const TextStream& stream,
                                              const char* attr) {
  if (!stream) {
    Fatal("AttributeError",
          Str("'NoneType' object has no attribute '") + attr + "'");
  }
  return *stream;
}

inline bool StreamClosed(const TextStream& stream) {
  const auto& ops = RequireTextStream(stream, "closed");
  return ops.closed && ops.closed();
}

inline Str StreamMode(const TextStream& stream) {
  const auto& ops = RequireTextStream(stream, "mode");
  return ops.mode;
}

inline void StreamClose(const TextStream& stream) {
  const auto& ops = RequireTextStream(stream, "close");
  if (!ops.close) Fatal("AttributeError", "stream has no attribute 'close'");
  ops.close();
}

inline const TextStreamOps& RequireOpenTextStream(const TextStream& stream,
                                                  const char* attr) {
  const auto& ops = RequireTextStream(stream, attr);
  if (ops.standard && ops.closed && ops.closed())
    Fatal("ValueError", "I/O operation on closed file.");
  return ops;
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
  if (stream.get() == OriginalStdin().get()) return OriginalStdinBufferStream();
  return stream;
}

inline int64_t StreamFileno(const TextStream& stream) {
  const auto& fileno = RequireOpenTextStream(stream, "fileno").fileno;
  if (!fileno) Fatal("UnsupportedOperation", "fileno");
  return fileno();
}

inline Str StreamRead(const TextStream& stream,
                      StreamSize size = std::nullopt) {
  const auto& read = RequireOpenTextStream(stream, "read").read;
  if (!read) Fatal("OSError", "not readable");
  return read(size);
}

inline Str StreamReadline(const TextStream& stream,
                          StreamSize size = std::nullopt) {
  const auto& read = RequireOpenTextStream(stream, "readline").readline;
  if (!read) Fatal("OSError", "not readable");
  return read(size);
}

// readline() for line iteration. The line keeps its trailing newline and an
// empty view means the end of the stream. The original standard input is read
// through the shared block buffer; other streams use their readline method.
inline LineView ReadLineView(const TextStream& stream) {
  const auto& ops = RequireOpenTextStream(stream, "readline");
  if (stream.get() == OriginalStdin().get())
    return OriginalStdinBuffer().ReadLine(std::nullopt);
  if (!ops.readline) Fatal("OSError", "not readable");
  return LineView(ops.readline(std::nullopt));
}

inline List<Str> StreamReadlines(const TextStream& stream,
                                 StreamSize hint = std::nullopt) {
  const auto& read = RequireOpenTextStream(stream, "readlines").readline;
  if (!read) Fatal("OSError", "not readable");
  List<Str> lines;
  int64_t total = 0;
  for (;;) {
    Str line = read(std::nullopt);
    if (line.empty()) break;
    total += static_cast<int64_t>(line.size());
    lines.vec().push_back(std::move(line));
    if (hint.value_or(0) > 0 && total > *hint) break;
  }
  return lines;
}

inline List<Str> AsList(const TextStream& stream) {
  return StreamReadlines(stream);
}

inline int64_t StreamWrite(const TextStream& stream, const Str& text) {
  const auto& write = RequireOpenTextStream(stream, "write").write;
  if (!write) Fatal("OSError", "not writable");
  return write(text);
}

inline void StreamWritelines(const TextStream& stream, const List<Str>& lines) {
  for (const auto& line : lines.vec()) StreamWrite(stream, line);
}

inline void StreamFlush(const TextStream& stream) {
  RequireOpenTextStream(stream, "flush").flush();
}

inline void FlushStdio() {
  if (Stdout() && !StreamClosed(Stdout())) StreamFlush(Stdout());
  if (OriginalStderr() && !StreamClosed(OriginalStderr()))
    StreamFlush(OriginalStderr());
}

template <typename F>
F StreamCallback(const std::optional<F>& callback) {
  if (!callback) Fatal("TypeError", "'NoneType' object is not callable");
  return *callback;
}

inline Str StreamGetvalue(const TextStream& stream) {
  const auto& getvalue = RequireTextStream(stream, "getvalue").getvalue;
  if (!getvalue) Fatal("AttributeError", "stream has no attribute 'getvalue'");
  return getvalue();
}

inline void Out(const Str& text, bool to_stderr = false) {
  const auto stream = to_stderr ? OriginalStderr() : Stdout();
  if (stream) StreamWrite(stream, text);
}

template <typename... Args>
void Print(const Args&... args) {
  Str out;
  std::string_view sep;
  ((out += sep, out += ToStr(args), sep = " "), ...);
  out += '\n';
  if (const auto& stream = Stdout()) StreamWrite(stream, out);
}

// print(*args, sep=sep, end=end)
template <typename... Args>
void PrintTo(const TextStream& stream, const Str& sep, const Str& end,
             const Args&... args) {
  Str out;
  std::string_view before;
  ((out += before, out += ToStr(args), before = sep), ...);
  out += end;
  if (stream) StreamWrite(stream, out);
}

inline void StreamFlushIf(const TextStream& stream, bool enabled) {
  if (enabled && stream) StreamFlush(stream);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_IO_H_
