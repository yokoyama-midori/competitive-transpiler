// ---------------------------------------------------------------------------
// io.BytesIO and io.StringIO: an in-memory stream with a position. The handle
// is a reference (copies share the stream), as a Python object is. A StringIO
// counts positions in bytes, because str is taken to be ASCII.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_39_IO_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_39_IO_H_
#include "00_prelude.h"
#include "07_io.h"
#include "32_exceptions.h"
#include "31_bytes.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

template <typename S, bool kText>
class MemoryStream {
 public:
  MemoryStream() : st_(std::make_shared<State>()) {}
  explicit MemoryStream(const S& initial) : st_(std::make_shared<State>()) {
    st_->buf = initial;
  }

  S Read(std::optional<int64_t> size) const {
    State& s = Open();
    if (s.pos >= s.buf.size()) return S();
    size_t take = s.buf.size() - s.pos;
    const int64_t n = size.value_or(-1);
    if (n >= 0 && static_cast<size_t>(n) < take) take = static_cast<size_t>(n);
    S out(s.buf.substr(s.pos, take));
    s.pos += take;
    return out;
  }

  S ReadLine(std::optional<int64_t> size) const {
    State& s = Open();
    if (s.pos >= s.buf.size()) return S();
    size_t end = s.buf.find('\n', s.pos);
    end = end == std::string::npos ? s.buf.size() : end + 1;
    const int64_t n = size.value_or(-1);
    if (n >= 0 && s.pos + static_cast<size_t>(n) < end)
      end = s.pos + static_cast<size_t>(n);
    S out(s.buf.substr(s.pos, end - s.pos));
    s.pos = end;
    return out;
  }

  List<S> ReadLines(std::optional<int64_t> hint) const {
    Open(true);
    List<S> lines;
    int64_t total = 0;
    const int64_t h = hint.value_or(0);
    while (st_->pos < st_->buf.size()) {
      S line = ReadLine(std::nullopt);
      total += static_cast<int64_t>(line.size());
      lines.vec().push_back(std::move(line));
      if (h > 0 && total >= h) break;
    }
    return lines;
  }

  int64_t Write(const S& data) const {
    State& s = Open();
    const size_t n = data.size();
    if (n == 0) return 0;
    if (s.pos > s.buf.size())
      s.buf.resize(s.pos, '\0');  // writing past the end pads with zeros
    if (s.pos + n > s.buf.size()) s.buf.resize(s.pos + n);
    s.buf.replace(s.pos, n, data);
    s.pos += n;
    return static_cast<int64_t>(n);
  }

  NoneType WriteLines(const List<S>& lines)
      const {  // these return None, so that their value can be used
    for (const auto& line : lines.vec()) Write(line);
    return NoneType{};
  }

  S GetValue() const { return S(Open().buf); }

  const void* Identity() const { return st_.get(); }

  int64_t Seek(Idx offset, Idx whence) const {
    State& s = Open();
    if (whence < 0 || whence > 2) {
      Fatal("ValueError", std::string(kText ? "Invalid" : "invalid") +
                              " whence (" + std::to_string(whence) +
                              ", should be 0, 1 or 2)");
    }
    if (whence == 0) {
      if (offset < 0) {
        Fatal("ValueError", std::string(kText ? "Negative seek position "
                                              : "negative seek value ") +
                                std::to_string(offset));
      }
      s.pos = static_cast<size_t>(offset);
    } else if (kText) {  // a StringIO can only seek to the current position or
                         // the end
      if (offset != 0) Fatal("OSError", "Can't do nonzero cur-relative seeks");
      if (whence == 2) s.pos = s.buf.size();
    } else {  // a BytesIO clamps at 0
      const int64_t base = whence == 1 ? static_cast<int64_t>(s.pos)
                                       : static_cast<int64_t>(s.buf.size());
      s.pos = base + offset < 0 ? 0 : static_cast<size_t>(base + offset);
    }
    return static_cast<int64_t>(s.pos);
  }

  int64_t Tell() const { return static_cast<int64_t>(Open().pos); }

  int64_t Truncate(std::optional<int64_t> size) const {
    State& s = Open();
    const int64_t n = size.value_or(static_cast<int64_t>(s.pos));
    if (n < 0) {
      Fatal("ValueError", std::string(kText ? "Negative size value "
                                            : "negative size value ") +
                              std::to_string(n));
    }
    if (static_cast<size_t>(n) < s.buf.size())
      s.buf.resize(static_cast<size_t>(n));  // it never grows
    return n;
  }

  NoneType Close() const {
    st_->closed = true;
    st_->buf.clear();
    return NoneType{};
  }
  bool Closed() const { return st_->closed; }
  NoneType Flush() const {
    if (!kText) Open();  // flush on a closed StringIO is not an error
    return NoneType{};
  }
  bool Readable() const { return Open(), true; }
  bool Writable() const { return Open(), true; }
  bool Seekable() const { return Open(), true; }
  bool Isatty() const { return Open(), false; }
  int64_t Fileno() const {
    Fatal("UnsupportedOperation", "fileno");
  }

 private:
  struct State {
    std::string buf;
    size_t pos = 0;
    bool closed = false;
  };

  // The message of CPython's StringIO has no full stop, except in readlines
  // (which is IOBase's method).
  State& Open(bool dotted = false) const {
    if (st_->closed)
      Fatal("ValueError", (kText && !dotted) ? "I/O operation on closed file"
                                             : "I/O operation on closed file.");
    return *st_;
  }

  std::shared_ptr<State> st_;
};

using BytesIO = MemoryStream<Bytes, false>;
using StringIO = MemoryStream<Str, true>;

template <typename S, bool kText>
List<S> AsList(const MemoryStream<S, kText>& stream) {
  return stream.ReadLines(std::nullopt);
}

inline bool Truth(const StringIO&) { return true; }

inline const void* TextStreamIdentity(const StringIO& stream) {
  return stream.Identity();
}

inline TextStream TextStreamOf(const StringIO& stream) {
  return std::make_shared<TextStreamOps>(TextStreamOps{
      [stream](StreamSize size) { return stream.Read(size); },
      [stream](StreamSize size) { return stream.ReadLine(size); },
      [stream](const Str& text) { return stream.Write(text); },
      [stream] { stream.Flush(); }, [stream] { return stream.GetValue(); },
      TextStreamIdentity(stream), [stream] { return stream.Fileno(); },
      [stream] { stream.Close(); }, [stream] { return stream.Closed(); }});
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_39_IO_H_
