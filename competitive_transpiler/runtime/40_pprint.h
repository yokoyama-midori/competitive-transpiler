// ---------------------------------------------------------------------------
// pprint: build a tree of display nodes, then fit each group or literal to the
// available line width. Strings are taken to be ASCII, so len() is a byte
// count.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_40_PPRINT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_40_PPRINT_H_
#include "00_prelude.h"
#include "07_io.h"
#include "32_exceptions.h"
#include "21_vtuple.h"
#include "31_bytes.h"
#include "34_str_methods2.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

struct PNode {
  enum Kind { kAtom, kStr, kBytes, kList, kTuple, kSet, kDict };
  Kind kind = kAtom;
  std::string rep;            // single-line spelling
  std::string text;           // the value of a str or bytes
  std::vector<PNode> items;   // the elements (a dict: the keys)
  std::vector<PNode> values;  // a dict: the values

  std::pair<std::string_view, std::string_view> Brackets(size_t count) const {
    if (kind == kList) return {"[", "]"};
    if (kind == kTuple) return {"(", count == 1 ? ",)" : ")"};
    return {"{", "}"};
  }

  void SpellGroup(size_t count, bool elide = false) {
    const auto [open, close] = Brackets(count);
    rep = open;
    if (elide) rep += "...";
    for (size_t i = 0; i < items.size(); ++i) {
      if (i != 0) rep += ", ";
      rep += items[i].rep;
      if (kind == kDict) {
        rep += ": ";
        rep += values[i].rep;
      }
    }
    rep += close;
  }
};

struct PPrintConfig {
  int64_t indent = 1;
  int64_t width = 80;
  std::optional<int64_t> depth;
  bool compact = false;
  bool sort_dicts = true;
};

template <typename T>
PNode PMakeNode(const T& x, const PPrintConfig& c, int64_t level) {
  PNode n;
  n.rep = Repr(x);
  return n;
}

inline PNode PMakeNode(const Str& x, const PPrintConfig&, int64_t) {
  PNode n;
  n.kind = PNode::kStr;
  n.rep = Repr(x);
  n.text = x;
  return n;
}

inline PNode PMakeNode(const Bytes& x, const PPrintConfig&, int64_t) {
  PNode n;
  n.kind = PNode::kBytes;
  n.rep = Repr(x);
  n.text = x;
  return n;
}

template <typename T>
PNode PMakeNode(const std::optional<T>& x, const PPrintConfig& c,
                int64_t level) {
  if (!x) {
    PNode n;
    n.rep = "None";
    return n;
  }
  return PMakeNode(*x, c, level);
}

// A sequence (list, tuple, set): format is "[%s]", "(%s)", "(%s,)" or "{%s}".
template <typename It>
PNode PMakeSequence(PNode::Kind kind, It first, It last, size_t count,
                    const PPrintConfig& c, int64_t level,
                    const std::string& set_repr) {
  PNode n;
  n.kind = kind;
  const bool elide =
      kind != PNode::kSet && count != 0 && c.depth && level >= *c.depth;
  if (!elide) {
    for (It it = first; it != last; ++it)
      n.items.push_back(PMakeNode(*it, c, level + 1));
  }
  // Sets use insertion order in the plain representation and sorted items when
  // expanded.
  if (kind == PNode::kSet)
    n.rep = set_repr;
  else
    n.SpellGroup(count, elide);
  return n;
}

template <typename T>
PNode PMakeNode(const List<T>& x, const PPrintConfig& c, int64_t level) {
  return PMakeSequence(PNode::kList, x.vec().begin(), x.vec().end(),
                       x.vec().size(), c, level, "");
}

template <typename T>
PNode PMakeNode(const VTuple<T>& x, const PPrintConfig& c, int64_t level) {
  return PMakeSequence(PNode::kTuple, x.vec().begin(), x.vec().end(),
                       x.vec().size(), c, level, "");
}

template <typename... Ts>
PNode PMakeNode(const std::tuple<Ts...>& x, const PPrintConfig& c,
                int64_t level) {
  PNode n;
  n.kind = PNode::kTuple;
  constexpr size_t count = sizeof...(Ts);
  const bool elide = count != 0 && c.depth && level >= *c.depth;
  if (!elide) {
    std::apply(
        [&](const auto&... e) {
          (n.items.push_back(PMakeNode(e, c, level + 1)), ...);
        },
        x);
  }
  n.SpellGroup(count, elide);
  return n;
}

template <typename T>
PNode PMakeNode(const Set<T>& x, const PPrintConfig& c, int64_t level) {
  std::vector<T> elems;
  x.ForEach([&](const T& v) { elems.push_back(v); });
  std::stable_sort(elems.begin(), elems.end(),
                   [](const T& a, const T& b) { return a < b; });
  return PMakeSequence(PNode::kSet, elems.begin(), elems.end(), elems.size(), c,
                       level, Repr(x));
}

template <typename K, typename V>
PNode PMakeNode(const Dict<K, V>& x, const PPrintConfig& c, int64_t level) {
  PNode n;
  n.kind = PNode::kDict;
  if (x.size() == 0 || (c.depth && level >= *c.depth)) {
    n.SpellGroup(x.size(), x.size() != 0);
    return n;
  }
  std::vector<const typename Dict<K, V>::Entry*> entries;
  x.ForEach(
      [&](const typename Dict<K, V>::Entry& e) { entries.push_back(&e); });
  if (c.sort_dicts) {
    std::stable_sort(
        entries.begin(), entries.end(),
        [](const auto* a, const auto* b) { return a->first < b->first; });
  }
  for (const auto* e : entries) {
    n.items.push_back(PMakeNode(e->first, c, level + 1));
    n.values.push_back(PMakeNode(e->second, c, level + 1));
  }
  n.SpellGroup(entries.size());
  return n;
}

class PrettyPrinter {
 public:
  explicit PrettyPrinter(const PPrintConfig& c) : c_(c) {}

  std::string Run(const PNode& root) {
    Format(root, 0, 0, 0);
    return out_;
  }

 private:
  void Format(const PNode& n, int64_t column, int64_t suffix, int64_t level) {
    const int64_t flat_width = static_cast<int64_t>(n.rep.size());
    if (flat_width <= c_.width - column - suffix) {
      out_ += n.rep;
      return;
    }
    switch (n.kind) {
      case PNode::kStr:
        PStr(n, column, suffix, level + 1);
        return;
      case PNode::kBytes:
        PBytes(n, column, suffix, level + 1);
        return;
      case PNode::kDict:
      case PNode::kList:
      case PNode::kTuple:
        RenderGroup(n, column, suffix, level + 1);
        return;
      case PNode::kSet:
        if (!n.items.empty()) {
          RenderGroup(n, column, suffix, level + 1);
          return;
        }
        break;
      default:
        break;
    }
    out_ += n.rep;
  }

  void RenderGroup(const PNode& n, int64_t column, int64_t suffix,
                   int64_t level) {
    const auto [open, close] = n.Brackets(n.items.size());
    out_ += open;
    if (c_.indent > 1) out_.append(static_cast<size_t>(c_.indent - 1), ' ');
    const int64_t align = column + c_.indent;
    const std::string line_break =
        ",\n" + std::string(static_cast<size_t>(align), ' ');
    const bool mapping = n.kind == PNode::kDict;
    int64_t packed_width = 0;
    for (size_t i = 0; i < n.items.size(); ++i) {
      const PNode& item = n.items[i];
      const bool last = i + 1 == n.items.size();
      const int64_t reserve =
          last ? suffix + static_cast<int64_t>(close.size()) : 1;
      if (mapping) {
        if (i != 0) out_ += line_break;
        out_ += item.rep;
        out_ += ": ";
        Format(n.values[i], align + static_cast<int64_t>(item.rep.size()) + 2,
               reserve, level);
        continue;
      }
      const int64_t cost = static_cast<int64_t>(item.rep.size()) + 2;
      const int64_t capacity = c_.width - align + 1 - (last ? reserve : 0);
      const bool pack = c_.compact && cost <= capacity;
      const bool join =
          pack && packed_width != 0 && cost <= capacity - packed_width;
      if (i != 0) out_ += join ? ", " : line_break;
      if (pack) {
        out_ += item.rep;
        packed_width = (join ? packed_width : 0) + cost;
      } else {
        Format(item, align, reserve, level);
        packed_width = 0;
      }
    }
    out_ += close;
  }

  // Pack indivisible input spans into literals. Measure the escaped spelling,
  // since a backslash, quote or control character can change the output width.
  template <typename Next, typename Quote>
  static void PackLiteral(const Str& input, int64_t width, int64_t suffix,
                          Next next, Quote quote,
                          std::vector<std::string>& lines) {
    size_t start = 0;
    for (size_t pos = 0; pos < input.size();) {
      const size_t end = next(pos);
      const int64_t limit = width - (end == input.size() ? suffix : 0);
      if (start<pos&& static_cast<int64_t>(
              quote(input.substr(start, end - start)).size())>
              limit) {
        lines.push_back(quote(input.substr(start, pos - start)));
        start = pos;
      }
      pos = end;
    }
    if (start < input.size()) lines.push_back(quote(input.substr(start)));
  }

  void EmitLiterals(const std::vector<std::string>& lines, int64_t column,
                    bool wrap) {
    if (wrap) out_ += '(';
    const std::string separator =
        "\n" + std::string(static_cast<size_t>(column), ' ');
    for (size_t i = 0; i < lines.size(); ++i) {
      if (i != 0) out_ += separator;
      out_ += lines[i];
    }
    if (wrap) out_ += ')';
  }

  void PStr(const PNode& n, int64_t indent, int64_t allowance, int64_t level) {
    const bool wrap = level == 1;
    const int64_t column = indent + wrap;
    const int64_t width = c_.width - column;
    const int64_t suffix = allowance + wrap;
    const List<Str> logical_lines = SplitLines(n.text, true);
    std::vector<std::string> literals;
    const auto quote = [](const Str& s) { return Repr(s); };
    for (size_t i = 0; i < logical_lines.vec().size(); ++i) {
      const Str& line = logical_lines.vec()[i];
      const int64_t reserve = i + 1 == logical_lines.vec().size() ? suffix : 0;
      std::string whole = quote(line);
      if (static_cast<int64_t>(whole.size()) <= width - reserve) {
        literals.push_back(std::move(whole));
        continue;
      }
      PackLiteral(
          line, width, reserve,
          [&](size_t end) {
            while (end < line.size() && !IsSpaceChar(line[end])) ++end;
            while (end < line.size() && IsSpaceChar(line[end])) ++end;
            return end;
          },
          quote, literals);
    }
    if (literals.size() <= 1) {
      out_ += n.rep;
      return;
    }
    EmitLiterals(literals, column, wrap);
  }

  void PBytes(const PNode& n, int64_t indent, int64_t allowance,
              int64_t level) {
    if (n.text.size() <= 4) {
      out_ += n.rep;
      return;
    }
    const bool wrap = level == 1;
    const int64_t column = indent + wrap;
    // The trailing reservation applies only to a final partial four-byte group.
    const int64_t suffix = n.text.size() % 4 != 0 ? allowance + wrap : 0;
    std::vector<std::string> literals;
    PackLiteral(
        n.text, c_.width - column, suffix,
        [&](size_t pos) {
          return pos + std::min<size_t>(4, n.text.size() - pos);
        },
        [](const Str& s) { return Repr(Bytes(s)); }, literals);
    EmitLiterals(literals, column, wrap);
  }

  static bool IsSpaceChar(char ch) {
    return ch == ' ' || ch == '\t' || ch == '\n' || ch == '\r' || ch == '\f' ||
           ch == '\v';
  }

  PPrintConfig c_;
  std::string out_;
};

// pprint.pformat(object, ...): the arguments are checked as
// PrettyPrinter.__init__ does.
template <typename T>
Str PFormat(const T& object, int64_t indent, int64_t width,
            std::optional<int64_t> depth, bool compact, bool sort_dicts) {
  if (indent < 0) Fatal("ValueError", "indent must be >= 0");
  if (depth && *depth <= 0) Fatal("ValueError", "depth must be > 0");
  if (width == 0) Fatal("ValueError", "width must be != 0");
  PPrintConfig c;
  c.indent = indent;
  c.width = width;
  c.depth = depth;
  c.compact = compact;
  c.sort_dicts = sort_dicts;
  return PrettyPrinter(c).Run(PMakeNode(object, c, 0));
}

// pprint.pprint(object): the text and a newline, to stdout (which == 0) or
// stderr (which == 1).
inline NoneType PPrintOut(const Str& text, int which) {
  Out(text + "\n", which == 1);
  return NoneType{};
}

// pprint.pprint(object, stream=a StringIO)
template <typename Stream>
NoneType PPrintTo(const Stream& stream, const Str& text) {
  stream.Write(text + "\n");
  return NoneType{};
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_40_PPRINT_H_
