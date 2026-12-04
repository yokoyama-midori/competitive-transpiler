// ---------------------------------------------------------------------------
// Input and output
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_07_IO_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_07_IO_H_
#include "00_prelude.h"
#include "06_to_str.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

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
};

using TextStream = std::shared_ptr<const TextStreamOps>;

inline bool Truth(const TextStream& stream) { return bool(stream); }

inline const TextStream& OriginalStdin() {
  static const auto stream = [] {
    auto closed = std::make_shared<bool>(false);
    return TextStream(std::make_shared<TextStreamOps>(
        TextStreamOps{[](StreamSize size) {
                        if (size.value_or(-1) < 0) {
                          return Str(std::istreambuf_iterator<char>(std::cin),
                                     std::istreambuf_iterator<char>());
                        }
                        Str result;
                        for (int64_t i = 0; i < *size; ++i) {
                          const auto ch = std::cin.get();
                          if (ch == std::char_traits<char>::eof()) break;
                          result.push_back(static_cast<char>(ch));
                        }
                        return result;
                      },
                      [](StreamSize size) {
                        Str line;
                        if (size.value_or(-1) < 0) {
                          if (!std::getline(std::cin, line)) return line;
                          if (!std::cin.eof()) line.push_back('\n');
                        } else {
                          while (line.size() < static_cast<size_t>(*size)) {
                            const auto ch = std::cin.get();
                            if (ch == std::char_traits<char>::eof()) break;
                            line.push_back(static_cast<char>(ch));
                            if (ch == '\n') break;
                          }
                        }
                        return line;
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

inline TextStream OriginalOutput(FILE* file) {
  auto closed = std::make_shared<bool>(false);
  return std::make_shared<TextStreamOps>(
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
    if (hint.value_or(0) > 0 && total >= *hint) break;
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

inline void StreamFlush(const TextStream& stream) {
  RequireOpenTextStream(stream, "flush").flush();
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

// print(*args, sep=sep, end=end)
template <typename... Args>
void Print(const TextStream& stream, const Str& sep, const Str& end,
           const Args&... args) {
  std::string out;
  bool first = true;
  (
      (void)[&] {
        if (!first) out += sep;
        first = false;
        out += ToStr(args);
      }(),
      ...);
  out += end;
  if (stream) StreamWrite(stream, out);
}

// print(*list): each starred argument is wrapped in Spread().
template <typename T>
struct SpreadArg {
  const List<T>& list;
};

template <typename T>
SpreadArg<T> Spread(const List<T>& list) {
  return SpreadArg<T>{list};
}

template <typename T>
void AppendPart(std::vector<Str>& parts, const T& value) {
  parts.push_back(ToStr(value));
}

template <typename T>
void AppendPart(std::vector<Str>& parts, const SpreadArg<T>& spread) {
  for (const auto& item : spread.list.vec()) parts.push_back(ToStr(item));
}

template <typename... Args>
void PrintSpread(const TextStream& stream, const Str& sep, const Str& end,
                 const Args&... args) {
  std::vector<Str> parts;
  (AppendPart(parts, args), ...);
  std::string out;
  for (size_t i = 0; i < parts.size(); ++i) {
    if (i > 0) out += sep;
    out += parts[i];
  }
  out += end;
  if (stream) StreamWrite(stream, out);
}

inline void StreamFlushIf(const TextStream& stream, bool enabled) {
  if (enabled && stream) StreamFlush(stream);
}

inline Str Input(const Str& prompt = "") {
  if (!Stdin()) Fatal("RuntimeError", "input(): lost sys.stdin");
  if (!Stdout()) Fatal("RuntimeError", "input(): lost sys.stdout");
  if (!prompt.empty()) StreamWrite(Stdout(), prompt);
  StreamFlush(Stdout());
  Str line = StreamReadline(Stdin());
  if (line.empty()) Fatal("EOFError", "EOF when reading a line");
  if (line.back() == '\n') line.pop_back();
  return line;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_07_IO_H_
