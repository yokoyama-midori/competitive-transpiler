// ---------------------------------------------------------------------------
// re: a backtracking regular expression engine with the syntax and the
// semantics of Python's `re` (str patterns). Strings are ASCII (like the rest
// of the runtime): the text is matched byte by byte, and \d \w \s \b follow
// re.ASCII. Not supported (a NotImplementedError when the pattern is compiled):
// atomic groups, possessive quantifiers, conditional groups (?(1)a|b), \N{name}
// and \u \U above 0x7f. A match that recurses deeply (a group repeated tens of
// thousands of times) is rerun on a 1 GiB stack; beyond that it raises
// RecursionError.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_RE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_RE_H_
#include <exception>
#include <functional>
#include <bitset>
#include <unordered_map>
#include "prelude.h"
#include "exceptions.h"
#include "vtuple.h"
#include "win_fiber.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

enum ReFlagBits : int64_t {
  kReIgnoreCase = 2,
  kReLocale = 4,
  kReMultiline = 8,
  kReDotAll = 16,
  kReUnicode = 32,
  kReVerbose = 64,
  kReAscii = 256
};
constexpr size_t kReStackBytes =
    size_t{3}
    << 20;  // a match that uses more stack than this is rerun on a big stack
constexpr size_t kReBigStackBytes =
    size_t{1} << 30;  // the big stack (reserved, not committed)
constexpr size_t kReBigStackLimit =
    size_t{900} << 20;  // the deepest a match may go on the big stack
constexpr int64_t kReMaxRepeat = 4294967295LL;

struct ReNode;
using ReNodes = std::vector<ReNode>;

struct ReNode {
  enum Kind : uint8_t {
    kEmpty,
    kLit,
    kAny,
    kSet,
    kBol,
    kEol,
    kBos,
    kEos,
    kWordB,
    kNotWordB,
    kGroup,
    kSeq,
    kAlt,
    kRepeat,
    kBackref,
    kLook
  };
  Kind kind = kEmpty;
  bool dotall = false, multiline = false, icase = false;
  bool greedy = true, ahead = true, negate = false;
  unsigned char ch = 0;
  int group =
      -1;  // kGroup: the capture index (-1: not capturing); kBackref: the group
  int64_t min = 0, max = -1, width = 0;
  std::bitset<256> set;
  ReNodes kids;
};

struct ReCompiled {
  ReNode root;
  int ngroups = 0;
  std::vector<std::pair<std::string, int>>
      names;  // group names, in order of appearance
  std::string pattern;
  int64_t flags = 0;
  bool nullable = true;
  std::bitset<256>
      first;  // the bytes a match can start with (meaningful when !nullable)
};

[[noreturn]] inline void ReError(const std::string& msg, int64_t pos = -1) {
  Fatal("Exception",
        pos < 0 ? msg : msg + " at position " + std::to_string(pos));
}

inline bool ReIsWord(unsigned char c) {
  return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'z') ||
         (c >= 'A' && c <= 'Z') || c == '_';
}
inline bool ReIsSpace(unsigned char c) {
  return c == ' ' || (c >= '\t' && c <= '\r');
}
inline bool ReIsDigit(unsigned char c) { return c >= '0' && c <= '9'; }
inline bool ReIsAlpha(unsigned char c) {
  return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
}
inline unsigned char ReOtherCase(unsigned char c) {
  if (c >= 'a' && c <= 'z') return static_cast<unsigned char>(c - 32);
  if (c >= 'A' && c <= 'Z') return static_cast<unsigned char>(c + 32);
  return c;
}

// ---- Parser (sre_parse)

class ReParser {
 public:
  ReParser(const std::string& p, int64_t flags) : p_(p) {
    f_.icase = (flags & kReIgnoreCase) != 0;
    f_.multiline = (flags & kReMultiline) != 0;
    f_.dotall = (flags & kReDotAll) != 0;
    f_.verbose = (flags & kReVerbose) != 0;
  }

  ReNode Parse() {
    ReNode n = ParseAlt();
    if (i_ < p_.size())
      ReError("unbalanced parenthesis", static_cast<int64_t>(i_));
    return n;
  }
  int ngroups = 0;
  std::vector<std::pair<std::string, int>> names;

 private:
  struct Flags {
    bool icase = false, multiline = false, dotall = false, verbose = false;
  };
  const std::string& p_;
  size_t i_ = 0;
  Flags f_;
  std::vector<int>
      open_;  // groups being parsed (a backreference to them is an error)

  bool More() const { return i_ < p_.size(); }
  char Peek() const { return p_[i_]; }
  [[noreturn]] void Err(const std::string& msg, size_t at) const {
    ReError(msg, static_cast<int64_t>(at));
  }

  ReNode Lit(unsigned char c) const {
    ReNode n;
    if (f_.icase && ReIsAlpha(c)) {
      n.kind = ReNode::kSet;
      n.set[c] = true;
      n.set[ReOtherCase(c)] = true;
    } else {
      n.kind = ReNode::kLit;
      n.ch = c;
    }
    return n;
  }

  ReNode MakeSet(std::bitset<256> set, bool negate) const {
    ReNode n;
    n.kind = ReNode::kSet;
    if (f_.icase) {
      for (int c = 0; c < 256; ++c) {
        if (set[static_cast<size_t>(c)])
          set[ReOtherCase(static_cast<unsigned char>(c))] = true;
      }
    }
    n.set = negate ? ~set : set;
    return n;
  }

  ReNode ParseAlt() {
    std::vector<ReNode> branches;
    branches.push_back(ParseSeq());
    while (More() && Peek() == '|') {
      ++i_;
      branches.push_back(ParseSeq());
    }
    if (branches.size() == 1) return std::move(branches[0]);
    ReNode alt;
    alt.kind = ReNode::kAlt;
    alt.kids = std::move(branches);
    return alt;
  }

  // {m}, {m,}, {,n}, {m,n}: returns false (and leaves the position) when the
  // text is not a quantifier.
  bool BraceQuantifier(int64_t& lo, int64_t& hi) {
    size_t j = i_ + 1;
    std::string a, b;
    while (j < p_.size() && ReIsDigit(static_cast<unsigned char>(p_[j])))
      a.push_back(p_[j++]);
    bool comma = false;
    if (j < p_.size() && p_[j] == ',') {
      comma = true;
      ++j;
      while (j < p_.size() && ReIsDigit(static_cast<unsigned char>(p_[j])))
        b.push_back(p_[j++]);
    }
    if (j >= p_.size() || p_[j] != '}') return false;
    if (!comma && a.empty()) return false;  // "{}" is a literal
    lo = 0;
    hi = -1;
    auto num = [&](const std::string& s) {
      if (s.size() > 10 || std::stoll(s) >= kReMaxRepeat)
        ReError("the repetition number is too large", static_cast<int64_t>(j));
      return std::stoll(s);
    };
    if (!a.empty()) lo = num(a);
    if (comma) {
      if (!b.empty()) hi = num(b);
    } else {
      hi = lo;
    }
    if (hi >= 0 && hi < lo)
      ReError("min repeat greater than max repeat", static_cast<int64_t>(i_));
    i_ = j + 1;
    return true;
  }

  ReNode ParseSeq() {
    ReNode seq;
    seq.kind = ReNode::kSeq;
    while (More()) {
      const char c = Peek();
      if (f_.verbose) {
        if (ReIsSpace(static_cast<unsigned char>(c))) {
          ++i_;
          continue;
        }
        if (c == '#') {
          while (More() && Peek() != '\n') ++i_;
          continue;
        }
      }
      if (c == '|' || c == ')') break;
      int64_t lo = 0, hi = -1;
      bool quantifier = false;
      const size_t start = i_;
      if (c == '*') {
        quantifier = true;
        ++i_;
        lo = 0;
        hi = -1;
      } else if (c == '+') {
        quantifier = true;
        ++i_;
        lo = 1;
        hi = -1;
      } else if (c == '?') {
        quantifier = true;
        ++i_;
        lo = 0;
        hi = 1;
      } else if (c == '{') {
        quantifier = BraceQuantifier(lo, hi);
      }
      if (quantifier) {
        if (seq.kids.empty()) Err("nothing to repeat", start);
        ReNode& last = seq.kids.back();
        if (last.kind == ReNode::kBol || last.kind == ReNode::kEol ||
            last.kind == ReNode::kBos || last.kind == ReNode::kEos ||
            last.kind == ReNode::kWordB || last.kind == ReNode::kNotWordB) {
          Err("nothing to repeat", start);
        }
        if (last.kind == ReNode::kRepeat) Err("multiple repeat", start);
        bool greedy = true;
        if (More() && Peek() == '?') {
          greedy = false;
          ++i_;
        } else if (More() && Peek() == '+') {
          ReError("possessive quantifiers are not supported",
                  static_cast<int64_t>(i_));
        }
        ReNode rep;
        rep.kind = ReNode::kRepeat;
        rep.min = lo;
        rep.max = hi;
        rep.greedy = greedy;
        rep.kids.push_back(std::move(last));
        last = std::move(rep);
        continue;
      }
      seq.kids.push_back(ParseAtom());
    }
    if (seq.kids.size() == 1) return std::move(seq.kids[0]);
    return seq;
  }

  static int HexVal(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
  }

  // The character an escape (after the backslash, at i_) stands for, shared by
  // classes and the pattern body. Returns -1 when the escape is not a single
  // character (a category or an anchor); i_ is left after the escape.
  int ParseCharEscape(bool in_class) {
    const size_t at = i_ - 1;
    const char c = p_[i_++];
    switch (c) {
      case 'a':
        return 7;
      case 'f':
        return 12;
      case 'n':
        return 10;
      case 'r':
        return 13;
      case 't':
        return 9;
      case 'v':
        return 11;
      case '\\':
        return '\\';
      case 'x': {
        if (i_ + 1 < p_.size() + 0 && HexVal(p_[i_]) >= 0 &&
            HexVal(p_[i_ + 1]) >= 0) {
          const int v = HexVal(p_[i_]) * 16 + HexVal(p_[i_ + 1]);
          i_ += 2;
          if (v > 0x7f)
            ReError("non-ASCII characters are not supported",
                    static_cast<int64_t>(at));
          return v;
        }
        Err("incomplete escape \\x", at);
      }
      case 'u':
      case 'U':
      case 'N':
        ReError(std::string("escape \\") + c + " is not supported",
                static_cast<int64_t>(at));
      case '0': {
        int v = 0, n = 0;
        while (n < 2 && More() && Peek() >= '0' && Peek() <= '7') {
          v = v * 8 + (p_[i_++] - '0');
          ++n;
        }
        return v;
      }
      default:
        break;
    }
    if (c >= '1' && c <= '9') {
      if (in_class) {
        // an octal escape in a class: \1 \12 \123
        if (c <= '7' && More() && Peek() >= '0' && Peek() <= '7') {
          int v = c - '0';
          int n = 1;
          while (n < 3 && More() && Peek() >= '0' && Peek() <= '7') {
            v = v * 8 + (p_[i_++] - '0');
            ++n;
          }
          if (v > 0377) Err("octal escape value outside of range 0-0o377", at);
          return v;
        }
        if (c > '7') Err(std::string("bad escape \\") + c, at);
        return c - '0';
      }
      return -2 -
             (c -
              '0');  // a backreference or an octal escape: the caller decides
    }
    if (ReIsAlpha(static_cast<unsigned char>(c))) {
      if (in_class && c == 'b') return 8;
      return -1 - 1000 * c;  // a letter escape the caller handles (categories,
                             // anchors) or rejects
    }
    return static_cast<unsigned char>(c);
  }

  void AddCategory(std::bitset<256>& set, char c) const {
    for (int ch = 0; ch < 256; ++ch) {
      const auto u = static_cast<unsigned char>(ch);
      bool in = false;
      switch (c) {
        case 'd':
          in = ReIsDigit(u);
          break;
        case 'D':
          in = !ReIsDigit(u);
          break;
        case 'w':
          in = ReIsWord(u);
          break;
        case 'W':
          in = !ReIsWord(u);
          break;
        case 's':
          in = ReIsSpace(u);
          break;
        case 'S':
          in = !ReIsSpace(u);
          break;
        default:
          break;
      }
      if (in) set[static_cast<size_t>(ch)] = true;
    }
  }

  ReNode ParseClass() {
    const size_t at = i_;
    ++i_;  // [
    bool negate = false;
    if (More() && Peek() == '^') {
      negate = true;
      ++i_;
    }
    std::bitset<256> set;
    bool first = true;
    for (;;) {
      if (!More()) Err("unterminated character set", at);
      char c = p_[i_];
      if (c == ']' && !first) {
        ++i_;
        break;
      }
      first = false;
      int lo;
      ++i_;
      if (c == '\\') {
        if (!More()) Err("bad escape (end of pattern)", i_ - 1);
        const char e = Peek();
        if (e == 'd' || e == 'D' || e == 'w' || e == 'W' || e == 's' ||
            e == 'S') {
          ++i_;
          AddCategory(set, e);
          if (More() && Peek() == '-' && i_ + 1 < p_.size() &&
              p_[i_ + 1] != ']')
            Err("bad character range", i_ - 2);
          continue;
        }
        lo = ParseCharEscape(true);
        if (lo < 0) Err(std::string("bad escape \\") + e, i_ - 2);
      } else {
        lo = static_cast<unsigned char>(c);
      }
      if (More() && Peek() == '-' && i_ + 1 < p_.size() && p_[i_ + 1] != ']') {
        ++i_;
        const size_t range_at = i_;
        int hi;
        const char d = p_[i_++];
        if (d == '\\') {
          if (!More()) Err("bad escape (end of pattern)", i_ - 1);
          const char e = Peek();
          if (e == 'd' || e == 'D' || e == 'w' || e == 'W' || e == 's' ||
              e == 'S')
            Err("bad character range", range_at - 1);
          hi = ParseCharEscape(true);
          if (hi < 0) Err(std::string("bad escape \\") + e, i_ - 2);
        } else {
          hi = static_cast<unsigned char>(d);
        }
        if (hi < lo) Err("bad character range", range_at - 1);
        for (int x = lo; x <= hi; ++x) set[static_cast<size_t>(x)] = true;
      } else {
        set[static_cast<size_t>(lo)] = true;
      }
    }
    return MakeSet(set, negate);
  }

  ReNode ParseEscape() {
    const size_t at = i_;
    ++i_;  // backslash
    if (!More()) Err("bad escape (end of pattern)", at);
    const char e = Peek();
    ReNode n;
    switch (e) {
      case 'd':
      case 'D':
      case 'w':
      case 'W':
      case 's':
      case 'S': {
        ++i_;
        std::bitset<256> set;
        AddCategory(set, e);
        n.kind = ReNode::kSet;
        n.set = set;
        return n;
      }
      case 'A':
        ++i_;
        n.kind = ReNode::kBos;
        return n;
      case 'Z':
        ++i_;
        n.kind = ReNode::kEos;
        return n;
      case 'b':
        ++i_;
        n.kind = ReNode::kWordB;
        return n;
      case 'B':
        ++i_;
        n.kind = ReNode::kNotWordB;
        return n;
      default:
        break;
    }
    const int v = ParseCharEscape(false);
    if (v >= 0) return Lit(static_cast<unsigned char>(v));
    if (v <= -2 && v > -1000) {
      // \1..\99 a backreference, or an octal escape \123
      const int first = -2 - v;  // the first digit 1..9
      std::string digits(1, static_cast<char>('0' + first));
      if (More() && ReIsDigit(static_cast<unsigned char>(Peek()))) {
        // two or three digits
        const char d2 = Peek();
        if (first <= 7 && d2 >= '0' && d2 <= '7' && i_ + 1 < p_.size() &&
            p_[i_ + 1] >= '0' && p_[i_ + 1] <= '7') {
          const int oct = (first * 8 + (d2 - '0')) * 8 + (p_[i_ + 1] - '0');
          i_ += 2;
          if (oct > 0377)
            Err("octal escape value outside of range 0-0o377", at);
          return Lit(static_cast<unsigned char>(oct));
        }
        digits.push_back(p_[i_++]);
      }
      const int g = std::stoi(digits);
      if (g > ngroups)
        Err("invalid group reference " + std::to_string(g), at + 1);
      for (int o : open_) {
        if (o == g) Err("cannot refer to an open group", at);
      }
      n.kind = ReNode::kBackref;
      n.group = g;
      n.icase = f_.icase;
      return n;
    }
    Err(std::string("bad escape \\") + e, at);
  }

  std::string ParseName(char terminator, size_t at) {
    std::string name;
    while (More() && Peek() != terminator) name.push_back(p_[i_++]);
    if (!More())
      Err(terminator == '>' ? "missing >, unterminated name"
                            : "missing ), unterminated name",
          at);
    ++i_;
    if (name.empty()) Err("missing group name", at);
    bool ok = !ReIsDigit(static_cast<unsigned char>(name[0]));
    for (char c : name) ok = ok && ReIsWord(static_cast<unsigned char>(c));
    if (!ok) Err("bad character in group name '" + name + "'", at);
    return name;
  }

  ReNode Capture(ReNode inner, int index) const {
    ReNode g;
    g.kind = ReNode::kGroup;
    g.group = index;
    g.kids.push_back(std::move(inner));
    return g;
  }

  int GroupByName(const std::string& name) const {
    for (const auto& [nm, idx] : names) {
      if (nm == name) return idx;
    }
    return -1;
  }

  ReNode ParseGroup() {
    const size_t at = i_;
    ++i_;  // (
    if (!More()) Err("missing ), unterminated subpattern", at);
    if (Peek() != '?') {
      const int index = ++ngroups;
      open_.push_back(index);
      ReNode inner = ParseAlt();
      if (!More() || Peek() != ')')
        Err("missing ), unterminated subpattern", at);
      ++i_;
      open_.pop_back();
      return Capture(std::move(inner), index);
    }
    ++i_;  // ?
    if (!More()) Err("unexpected end of pattern", i_);
    const char c = p_[i_++];
    switch (c) {
      case ':': {
        ReNode inner = ParseAlt();
        if (!More() || Peek() != ')')
          Err("missing ), unterminated subpattern", at);
        ++i_;
        return Capture(std::move(inner), -1);
      }
      case '#': {
        while (More() && Peek() != ')') ++i_;
        if (!More()) Err("missing ), unterminated comment", at);
        ++i_;
        ReNode empty;
        return empty;
      }
      case 'P': {
        if (!More()) Err("unexpected end of pattern", i_);
        const char d = p_[i_++];
        if (d == '<') {
          const std::string name = ParseName('>', at);
          if (GroupByName(name) >= 0)
            Err("redefinition of group name '" + name + "' as group " +
                    std::to_string(ngroups + 1),
                at);
          const int index = ++ngroups;
          names.emplace_back(name, index);
          open_.push_back(index);
          ReNode inner = ParseAlt();
          if (!More() || Peek() != ')')
            Err("missing ), unterminated subpattern", at);
          ++i_;
          open_.pop_back();
          return Capture(std::move(inner), index);
        }
        if (d == '=') {
          const std::string name = ParseName(')', at);
          const int g = GroupByName(name);
          if (g < 0) Err("unknown group name '" + name + "'", at);
          for (int o : open_) {
            if (o == g) Err("cannot refer to an open group", at);
          }
          ReNode n;
          n.kind = ReNode::kBackref;
          n.group = g;
          n.icase = f_.icase;
          return n;
        }
        Err(std::string("unknown extension ?P") + d, at + 1);
      }
      case '=':
      case '!': {
        ReNode look;
        look.kind = ReNode::kLook;
        look.ahead = true;
        look.negate = c == '!';
        look.kids.push_back(ParseAlt());
        if (!More() || Peek() != ')')
          Err("missing ), unterminated subpattern", at);
        ++i_;
        return look;
      }
      case '<': {
        if (!More()) Err("unexpected end of pattern", i_);
        const char d = p_[i_++];
        if (d != '=' && d != '!')
          Err(std::string("unknown extension ?<") + d, at + 1);
        ReNode look;
        look.kind = ReNode::kLook;
        look.ahead = false;
        look.negate = d == '!';
        look.kids.push_back(ParseAlt());
        if (!More() || Peek() != ')')
          Err("missing ), unterminated subpattern", at);
        ++i_;
        int64_t lo = 0, hi = 0;
        Width(look.kids[0], lo, hi);
        if (lo != hi) Err("look-behind requires fixed-width pattern", at);
        look.width = lo;
        return look;
      }
      case '>':
        ReError("atomic groups are not supported", static_cast<int64_t>(at));
      case '(':
        ReError("conditional groups are not supported",
                static_cast<int64_t>(at));
      default:
        break;
    }
    // flags: (?aiLmsux) (global, only at the start), (?aiLmsux-imsx:...)
    // (scoped)
    --i_;
    Flags saved = f_;
    bool on = true, seen_flag = false;
    Flags nf = f_;
    while (More()) {
      const char d = Peek();
      if (d == 'i')
        nf.icase = on;
      else if (d == 'm')
        nf.multiline = on;
      else if (d == 's')
        nf.dotall = on;
      else if (d == 'x')
        nf.verbose = on;
      else if (d == 'a' || d == 'u' || d == 'L') {
        if (d == 'L')
          ReError("the LOCALE flag is not supported", static_cast<int64_t>(i_));
      } else if (d == '-') {
        if (!on) Err("bad inline flags: only one '-' allowed", i_);
        on = false;
        ++i_;
        if (!More()) Err("missing flag", i_);
        continue;
      } else {
        break;
      }
      seen_flag = true;
      ++i_;
    }
    if (!More()) Err("missing -, : or )", i_);
    const char end = p_[i_];
    if (!seen_flag && end != ':')
      Err(std::string("unknown extension ?") + p_[i_ - 0], at + 1);
    if (end == ')') {
      if (at != 0) Err("global flags not at the start of the expression", at);
      ++i_;
      f_ = nf;
      return ReNode();
    }
    if (end != ':') Err("unknown flag", i_);
    ++i_;
    f_ = nf;
    ReNode inner = ParseAlt();
    f_ = saved;
    if (!More() || Peek() != ')') Err("missing ), unterminated subpattern", at);
    ++i_;
    return Capture(std::move(inner), -1);
  }

  ReNode ParseAtom() {
    const char c = Peek();
    ReNode n;
    switch (c) {
      case '.':
        ++i_;
        n.kind = ReNode::kAny;
        n.dotall = f_.dotall;
        return n;
      case '^':
        ++i_;
        n.kind = ReNode::kBol;
        n.multiline = f_.multiline;
        return n;
      case '$':
        ++i_;
        n.kind = ReNode::kEol;
        n.multiline = f_.multiline;
        return n;
      case '[':
        return ParseClass();
      case '(':
        return ParseGroup();
      case '\\':
        return ParseEscape();
      default:
        ++i_;
        return Lit(static_cast<unsigned char>(c));
    }
  }

 public:
  // The smallest and the largest number of bytes a node can match (hi is -1 for
  // unbounded).
  static void Width(const ReNode& n, int64_t& lo, int64_t& hi) {
    switch (n.kind) {
      case ReNode::kLit:
      case ReNode::kAny:
      case ReNode::kSet:
        lo = hi = 1;
        return;
      case ReNode::kGroup:
        Width(n.kids[0], lo, hi);
        return;
      case ReNode::kSeq: {
        lo = hi = 0;
        for (const auto& k : n.kids) {
          int64_t l, h;
          Width(k, l, h);
          lo += l;
          hi = (hi < 0 || h < 0) ? -1 : hi + h;
        }
        return;
      }
      case ReNode::kAlt: {
        bool first = true;
        for (const auto& k : n.kids) {
          int64_t l, h;
          Width(k, l, h);
          if (first) {
            lo = l;
            hi = h;
            first = false;
          } else {
            lo = std::min(lo, l);
            hi = (hi < 0 || h < 0) ? -1 : std::max(hi, h);
          }
        }
        return;
      }
      case ReNode::kRepeat: {
        int64_t l, h;
        Width(n.kids[0], l, h);
        lo = l * n.min;
        hi = (n.max < 0 || h < 0) ? (h == 0 ? 0 : -1) : h * n.max;
        return;
      }
      case ReNode::kBackref:
        lo = 0;
        hi = -1;
        return;
      default:
        lo = hi = 0;
        return;
    }
  }
};

// The bytes a match of n can start with; returns whether n can match the empty
// string.
inline bool ReFirst(const ReNode& n, std::bitset<256>& set) {
  switch (n.kind) {
    case ReNode::kLit:
      set[n.ch] = true;
      return false;
    case ReNode::kAny:
      set.set();
      return false;
    case ReNode::kSet:
      set |= n.set;
      return false;
    case ReNode::kGroup:
      return ReFirst(n.kids[0], set);
    case ReNode::kSeq: {
      for (const auto& k : n.kids) {
        if (!ReFirst(k, set)) return false;
      }
      return true;
    }
    case ReNode::kAlt: {
      bool nullable = false;
      for (const auto& k : n.kids) nullable = ReFirst(k, set) || nullable;
      return nullable;
    }
    case ReNode::kRepeat: {
      const bool nullable = ReFirst(n.kids[0], set);
      return nullable || n.min == 0;
    }
    case ReNode::kBackref:
      set.set();
      return true;
    default:
      return true;  // anchors, lookarounds and the empty node match without
                    // consuming
  }
}

// ---- Matcher (backtracking with continuations)

struct ReState {
  const char* s;
  int64_t n;
  int64_t* marks;  // start and end of each group (index 0: the whole match), -1
                   // when unset
  size_t ncells = 0;
  const char* base = nullptr;  // an address in the frame that started the match
  size_t limit = 0;            // the deepest the stack may grow below base
};

struct ReDeepRecursion {};

struct ReCont {
  const void* ctx;
  bool (*fn)(const void*, int64_t);
  bool operator()(int64_t i) const { return fn(ctx, i); }
};
template <typename F>
inline ReCont ReMakeCont(const F& f) {
  return ReCont{&f, [](const void* c, int64_t i) {
                  return (*static_cast<const F*>(c))(i);
                }};
}

inline bool ReSingle(const ReNode& n) {
  return n.kind == ReNode::kLit || n.kind == ReNode::kAny ||
         n.kind == ReNode::kSet;
}
inline bool ReOne(const ReState& st, const ReNode& n, int64_t i) {
  if (i >= st.n) return false;
  const auto c = static_cast<unsigned char>(st.s[i]);
  switch (n.kind) {
    case ReNode::kLit:
      return c == n.ch;
    case ReNode::kAny:
      return n.dotall || c != '\n';
    default:
      return n.set[c];
  }
}

inline bool ReM(ReState& st, const ReNode& n, int64_t i, ReCont k);

inline bool ReSeq(ReState& st, const ReNodes& kids, size_t idx, int64_t i,
                  ReCont k) {
  while (idx < kids.size() && ReSingle(kids[idx])) {
    if (!ReOne(st, kids[idx], i)) return false;
    ++i;
    ++idx;
  }
  if (idx == kids.size()) return k(i);
  const auto next = [&](int64_t j) { return ReSeq(st, kids, idx + 1, j, k); };
  return ReM(st, kids[idx], i, ReMakeCont(next));
}

inline bool ReRep(ReState& st, const ReNode& n, int64_t count, int64_t i,
                  ReCont k) {
  const ReNode& child = n.kids[0];
  if (count < n.min) {
    const auto again = [&](int64_t j) { return ReRep(st, n, count + 1, j, k); };
    return ReM(st, child, i, ReMakeCont(again));
  }
  const bool can_more = n.max < 0 || count < n.max;
  const auto more = [&](int64_t j) {
    if (j == i)
      return k(j);  // an iteration that matched nothing is the last one
    return ReRep(st, n, count + 1, j, k);
  };
  if (n.greedy) {
    if (can_more && ReM(st, child, i, ReMakeCont(more))) return true;
    return k(i);
  }
  if (k(i)) return true;
  return can_more && ReM(st, child, i, ReMakeCont(more));
}

inline bool ReM(ReState& st, const ReNode& n, int64_t i, ReCont k) {
  {
    char probe;
    const size_t used = static_cast<size_t>(
        st.base > &probe ? st.base - &probe : &probe - st.base);
    if (used > st.limit) throw ReDeepRecursion{};
  }
  switch (n.kind) {
    case ReNode::kEmpty:
      return k(i);
    case ReNode::kLit:
    case ReNode::kAny:
    case ReNode::kSet:
      return ReOne(st, n, i) && k(i + 1);
    case ReNode::kBol:
      return (i == 0 || (n.multiline && st.s[i - 1] == '\n')) && k(i);
    case ReNode::kEol: {
      const bool at = i == st.n || (i == st.n - 1 && st.s[i] == '\n') ||
                      (n.multiline && st.s[i] == '\n');
      return at && k(i);
    }
    case ReNode::kBos:
      return i == 0 && k(i);
    case ReNode::kEos:
      return i == st.n && k(i);
    case ReNode::kWordB:
    case ReNode::kNotWordB: {
      const bool before =
          i > 0 && ReIsWord(static_cast<unsigned char>(st.s[i - 1]));
      const bool after =
          i < st.n && ReIsWord(static_cast<unsigned char>(st.s[i]));
      return ((before != after) == (n.kind == ReNode::kWordB)) && k(i);
    }
    case ReNode::kGroup: {
      if (n.group < 0) return ReM(st, n.kids[0], i, k);
      const size_t g = static_cast<size_t>(n.group) * 2;
      const auto done = [&](int64_t j) {
        const int64_t old_start = st.marks[g], old_end = st.marks[g + 1];
        st.marks[g] = i;
        st.marks[g + 1] = j;
        if (k(j)) return true;
        st.marks[g] = old_start;
        st.marks[g + 1] = old_end;
        return false;
      };
      return ReM(st, n.kids[0], i, ReMakeCont(done));
    }
    case ReNode::kSeq:
      return ReSeq(st, n.kids, 0, i, k);
    case ReNode::kAlt: {
      for (const auto& alt : n.kids) {
        if (ReM(st, alt, i, k)) return true;
      }
      return false;
    }
    case ReNode::kRepeat: {
      const ReNode& child = n.kids[0];
      if (ReSingle(child)) {
        int64_t limit = st.n - i;
        if (n.max >= 0 && n.max < limit) limit = n.max;
        if (n.greedy) {
          int64_t c = 0;
          while (c < limit && ReOne(st, child, i + c)) ++c;
          for (; c >= n.min; --c) {
            if (k(i + c)) return true;
          }
          return false;
        }
        int64_t c = 0;
        while (c < n.min) {
          if (c >= limit || !ReOne(st, child, i + c)) return false;
          ++c;
        }
        for (;;) {
          if (k(i + c)) return true;
          if (c >= limit || !ReOne(st, child, i + c)) return false;
          ++c;
        }
      }
      return ReRep(st, n, 0, i, k);
    }
    case ReNode::kBackref: {
      const size_t g = static_cast<size_t>(n.group) * 2;
      const int64_t a = st.marks[g], b = st.marks[g + 1];
      if (a < 0 || b < 0) return false;
      const int64_t len = b - a;
      if (i + len > st.n) return false;
      for (int64_t x = 0; x < len; ++x) {
        const auto p = static_cast<unsigned char>(st.s[a + x]),
                   q = static_cast<unsigned char>(st.s[i + x]);
        if (p != q && !(n.icase && ReOtherCase(p) == q)) return false;
      }
      return k(i + len);
    }
    case ReNode::kLook: {
      int64_t start = i;
      if (!n.ahead) {
        start = i - n.width;
        if (start < 0) return n.negate ? k(i) : false;
      }
      const std::vector<int64_t> saved(st.marks, st.marks + st.ncells);
      const auto yes = [](int64_t) { return true; };
      const auto at_end = [&](int64_t j) { return j == i; };
      const bool ok = n.ahead ? ReM(st, n.kids[0], start, ReMakeCont(yes))
                              : ReM(st, n.kids[0], start, ReMakeCont(at_end));
      if (n.negate) {
        std::copy(saved.begin(), saved.end(),
                  st.marks);  // a negative lookaround sets no group
        return !ok && k(i);
      }
      if (!ok) return false;
      if (k(i)) return true;
      std::copy(saved.begin(), saved.end(), st.marks);
      return false;
    }
  }
  return false;
}

inline std::shared_ptr<const ReCompiled> ReCompileCached(
    const std::string& pattern, int64_t flags) {
  static std::unordered_map<std::string, std::shared_ptr<const ReCompiled>>
      cache;
  const std::string key = std::to_string(flags) + ":" + pattern;
  const auto it = cache.find(key);
  if (it != cache.end()) return it->second;
  auto c = std::make_shared<ReCompiled>();
  ReParser parser(pattern, flags);
  c->root = parser.Parse();
  c->ngroups = parser.ngroups;
  c->names = parser.names;
  c->pattern = pattern;
  c->flags = flags;
  c->nullable = ReFirst(c->root, c->first);
  if (cache.size() > 512) cache.clear();
  cache[key] = c;
  return c;
}

// Searches s[0:endpos] from `pos`. mode: 0 search, 1 match (only at pos), 2
// fullmatch.
inline bool ReExecOn(const ReCompiled& c, const std::string& s, int64_t pos,
                     int64_t endpos, int mode, bool must_advance,
                     std::vector<int64_t>& marks, size_t limit) {
  char base_marker;
  ReState st{s.data(), endpos, nullptr, 0, &base_marker, limit};
  const size_t cells = static_cast<size_t>(c.ngroups + 1) * 2;
  marks.assign(cells, -1);
  st.marks = marks.data();
  st.ncells = cells;
  const int64_t last_start = mode == 0 ? endpos : std::min(pos, endpos);
  for (int64_t start = pos; start <= last_start; ++start) {
    if (mode == 0 && !c.nullable) {
      if (start >= endpos) break;
      if (!c.first[static_cast<unsigned char>(s[static_cast<size_t>(start)])])
        continue;
    }
    std::fill(marks.begin(), marks.end(), -1);
    int64_t end_at = -1;
    const auto finish = [&](int64_t j) {
      if (must_advance && start == pos && j == start) return false;
      if (mode == 2 && j != endpos) return false;
      end_at = j;
      return true;
    };
    if (ReM(st, c.root, start, ReMakeCont(finish))) {
      marks[0] = start;
      marks[1] = end_at;
      return true;
    }
  }
  return false;
}

// Retry on a larger stack, propagating exceptions to the caller.
#ifdef _WIN32
inline void ReRunOnBigStack(const std::function<void()>& fn) {
  WinFiber(fn, kReBigStackBytes).Resume();
}
#else
struct ReBigTask {
  const std::function<void()>* fn = nullptr;
  std::exception_ptr raised;
  ucontext_t main_context, run_context;
};
inline thread_local ReBigTask* re_big_task = nullptr;

inline void ReRunOnBigStack(const std::function<void()>& fn) {
  void* stack =
      mmap(nullptr, kReBigStackBytes, PROT_READ | PROT_WRITE,
           MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_STACK, -1, 0);
  if (stack == MAP_FAILED)
    Fatal("RecursionError", "maximum recursion depth exceeded in comparison");
  ReBigTask task;
  task.fn = &fn;
  ReBigTask* saved = re_big_task;
  re_big_task = &task;
  getcontext(&task.run_context);
  task.run_context.uc_stack.ss_sp = stack;
  task.run_context.uc_stack.ss_size = kReBigStackBytes;
  task.run_context.uc_link = &task.main_context;
  makecontext(
      &task.run_context,
      [] {
        ReBigTask* me = re_big_task;
        try {
          (*me->fn)();
        } catch (...) {
          me->raised = std::current_exception();
        }
      },
      0);
  swapcontext(&task.main_context, &task.run_context);
  munmap(stack, kReBigStackBytes);
  re_big_task = saved;
  if (task.raised) std::rethrow_exception(task.raised);
}
#endif

inline bool ReExec(const ReCompiled& c, const std::string& s, int64_t pos,
                   int64_t endpos, int mode, bool must_advance,
                   std::vector<int64_t>& marks) {
  try {
    return ReExecOn(c, s, pos, endpos, mode, must_advance, marks,
                    kReStackBytes);
  } catch (const ReDeepRecursion&) {
  }
  bool found = false;
  try {
    ReRunOnBigStack([&] {
      found = ReExecOn(c, s, pos, endpos, mode, must_advance, marks,
                       kReBigStackLimit);
    });
  } catch (const ReDeepRecursion&) {
    Fatal("RecursionError", "maximum recursion depth exceeded in comparison");
  }
  return found;
}

// ---- Objects

struct ReMatch {
  std::shared_ptr<const ReCompiled> c;
  std::shared_ptr<const std::string> s;
  std::vector<int64_t> marks;
  int64_t pos = 0, endpos = 0;

  int GroupIndex(Idx g) const {
    if (g < 0 || g > c->ngroups) Fatal("IndexError", "no such group");
    return static_cast<int>(g);
  }
  int GroupIndex(const Str& name) const {
    for (const auto& [nm, idx] : c->names) {
      if (nm == name) return idx;
    }
    Fatal("IndexError", "no such group");
  }
  std::optional<Str> At(int g) const {
    const int64_t a = marks[static_cast<size_t>(g) * 2],
                  b = marks[static_cast<size_t>(g) * 2 + 1];
    if (a < 0 || b < 0) return std::nullopt;
    return s->substr(static_cast<size_t>(a), static_cast<size_t>(b - a));
  }
  Str Group0() const { return *At(0); }
  std::optional<Str> Group(Idx g) const { return At(GroupIndex(g)); }
  std::optional<Str> Group(const Str& name) const {
    return At(GroupIndex(name));
  }
  template <typename A, typename B, typename... Rest>
  auto Group(const A& a, const B& b, const Rest&... rest) const {
    return VTuple<std::optional<Str>>(
        std::vector<std::optional<Str>>{Group(a), Group(b), Group(rest)...});
  }
  VTuple<std::optional<Str>> Groups(
      const std::optional<Str>& dflt = std::nullopt) const {
    std::vector<std::optional<Str>> out;
    for (int g = 1; g <= c->ngroups; ++g) {
      auto v = At(g);
      out.push_back(v.has_value() ? v : dflt);
    }
    return VTuple<std::optional<Str>>(std::move(out));
  }
  Dict<Str, std::optional<Str>> GroupDict(
      const std::optional<Str>& dflt = std::nullopt) const {
    Dict<Str, std::optional<Str>> d;
    for (const auto& [nm, idx] : c->names) {
      auto v = At(idx);
      d.Upsert(nm, std::optional<Str>()) = v.has_value() ? v : dflt;
    }
    return d;
  }
  template <typename G>
  int64_t Start(const G& g) const {
    return marks[static_cast<size_t>(GroupIndex(g)) * 2];
  }
  int64_t Start() const { return marks[0]; }
  template <typename G>
  int64_t End(const G& g) const {
    return marks[static_cast<size_t>(GroupIndex(g)) * 2 + 1];
  }
  int64_t End() const { return marks[1]; }
  template <typename G>
  std::tuple<int64_t, int64_t> Span(const G& g) const {
    return {Start(g), End(g)};
  }
  std::tuple<int64_t, int64_t> Span() const { return {marks[0], marks[1]}; }
  Str String() const { return *s; }
  std::optional<int64_t> LastIndex() const {
    // the group that matched last (the one whose end is the greatest; the
    // outermost on a tie)
    int64_t best = -1, best_end = -1;
    for (int g = 1; g <= c->ngroups; ++g) {
      const int64_t b = marks[static_cast<size_t>(g) * 2 + 1];
      if (b >= 0 && b >= best_end) {
        best = g;
        best_end = b;
      }
    }
    if (best < 0) return std::nullopt;
    return best;
  }
  std::optional<Str> LastGroup() const {
    const auto li = LastIndex();
    if (!li.has_value()) return std::nullopt;
    for (const auto& [nm, idx] : c->names) {
      if (idx == *li) return nm;
    }
    return std::nullopt;
  }
};

inline std::string ToStr(const ReMatch& m) {
  return "<re.Match object; span=(" + std::to_string(m.marks[0]) + ", " +
         std::to_string(m.marks[1]) + "), match=" +
         Repr(Str(m.s->substr(static_cast<size_t>(m.marks[0]),
                              static_cast<size_t>(m.marks[1] - m.marks[0])))) +
         ">";
}
inline std::string Repr(const ReMatch& m) { return ToStr(m); }

struct RePattern {
  std::shared_ptr<const ReCompiled> c;
};

inline bool Truth(const ReMatch&) {
  return true;
}  // like any object without __bool__ and __len__
inline bool Truth(const RePattern&) { return true; }

inline RePattern ReCompile(const Str& pattern, int64_t flags) {
  if ((flags & ~(kReIgnoreCase | kReMultiline | kReDotAll | kReUnicode |
                 kReVerbose | kReAscii | kReLocale | 128)) != 0) {
    ReError("unsupported flags");
  }
  return RePattern{ReCompileCached(pattern, flags)};
}
inline RePattern ReGet(const Str& pattern, int64_t flags) {
  return ReCompile(pattern, flags);
}
inline RePattern ReGet(const RePattern& pattern, int64_t flags) {
  if (flags != 0)
    Fatal("ValueError",
          "cannot process flags argument with a compiled pattern");
  return pattern;
}

inline std::optional<ReMatch> ReRun(const RePattern& p, const Str& s,
                                    int64_t pos, int64_t endpos, int mode) {
  const int64_t n = static_cast<int64_t>(s.size());
  if (pos < 0) pos = 0;
  if (endpos > n) endpos = n;
  if (endpos < 0) endpos = 0;
  ReMatch m;
  if (!ReExec(*p.c, s, pos, endpos, mode, false, m.marks)) return std::nullopt;
  m.c = p.c;
  m.s = std::make_shared<const std::string>(s);
  m.pos = pos;
  m.endpos = endpos;
  return m;
}

// Every match, left to right (empty matches included, but not twice at the same
// place): the loop of pattern_findall/finditer/sub/split.
template <typename F>
inline void ReForEach(const RePattern& p, const Str& s, int64_t limit, F&& f) {
  const int64_t n = static_cast<int64_t>(s.size());
  int64_t pos = 0, count = 0;
  bool must_advance = false;
  std::vector<int64_t> marks;
  while (pos <= n && (limit == 0 || count < limit)) {
    if (!ReExec(*p.c, s, pos, n, 0, must_advance, marks)) break;
    const int64_t b = marks[0], e = marks[1];
    f(marks);
    ++count;
    must_advance = e == b;
    pos = e;
  }
}

template <typename R>
inline R ReFindAll(const RePattern& p, const Str& s, int64_t pos,
                   int64_t endpos) {
  R out;
  const Str sub =
      endpos < static_cast<int64_t>(s.size())
          ? s.substr(0, static_cast<size_t>(std::max<int64_t>(endpos, 0)))
          : s;
  const int64_t base = std::max<int64_t>(pos, 0);
  const int ng = p.c->ngroups;
  int64_t at = base, count = 0;
  bool must_advance = false;
  std::vector<int64_t> marks;
  const int64_t n = static_cast<int64_t>(sub.size());
  (void)count;
  while (at <= n) {
    if (!ReExec(*p.c, sub, at, n, 0, must_advance, marks)) break;
    auto grp = [&](int g) {
      const int64_t a = marks[static_cast<size_t>(g) * 2],
                    b = marks[static_cast<size_t>(g) * 2 + 1];
      return a < 0 ? Str()
                   : sub.substr(static_cast<size_t>(a),
                                static_cast<size_t>(b - a));
    };
    if constexpr (std::is_same_v<R, List<Str>>) {
      out.vec().push_back(grp(ng == 0 ? 0 : 1));
    } else {
      std::vector<Str> items;
      for (int g = 1; g <= ng; ++g) items.push_back(grp(g));
      out.vec().push_back(VTuple<Str>(std::move(items)));
    }
    must_advance = marks[1] == marks[0];
    at = marks[1];
  }
  return out;
}

inline List<ReMatch> ReFindIter(const RePattern& p, const Str& s, int64_t pos,
                                int64_t endpos) {
  List<ReMatch> out;
  const int64_t n = std::min<int64_t>(endpos, static_cast<int64_t>(s.size()));
  auto shared = std::make_shared<const std::string>(s);
  int64_t at = std::max<int64_t>(pos, 0);
  bool must_advance = false;
  std::vector<int64_t> marks;
  while (at <= n) {
    if (!ReExec(*p.c, s, at, n, 0, must_advance, marks)) break;
    ReMatch m;
    m.c = p.c;
    m.s = shared;
    m.marks = marks;
    m.pos = pos;
    m.endpos = n;
    out.vec().push_back(std::move(m));
    must_advance = marks[1] == marks[0];
    at = marks[1];
  }
  return out;
}

// A replacement template (\1, \g<name>, \n, ...): literal pieces and group
// references.
struct ReTemplate {
  std::vector<std::pair<Str, int>>
      parts;  // (literal, group) : group -1 for a literal piece
};

inline ReTemplate ReParseTemplate(const ReCompiled& c, const Str& repl) {
  ReTemplate t;
  Str lit;
  auto flush = [&]() {
    if (!lit.empty()) t.parts.emplace_back(lit, -1);
    lit.clear();
  };
  auto group_by_name = [&](const Str& name) -> int {
    for (const auto& [nm, idx] : c.names) {
      if (nm == name) return idx;
    }
    Fatal("IndexError", "unknown group name '" + name + "'");
  };
  size_t i = 0;
  while (i < repl.size()) {
    const char ch = repl[i];
    if (ch != '\\') {
      lit.push_back(ch);
      ++i;
      continue;
    }
    if (i + 1 >= repl.size())
      ReError("bad escape (end of pattern)", static_cast<int64_t>(i));
    const char e = repl[i + 1];
    if (e == 'g') {
      if (i + 2 >= repl.size() || repl[i + 2] != '<')
        ReError("missing <", static_cast<int64_t>(i + 2));
      const size_t close = repl.find('>', i + 3);
      if (close == Str::npos)
        ReError("missing >, unterminated name", static_cast<int64_t>(i + 3));
      const Str name = repl.substr(i + 3, close - i - 3);
      if (name.empty())
        ReError("missing group name", static_cast<int64_t>(i + 3));
      int g;
      if (ReIsDigit(static_cast<unsigned char>(name[0]))) {
        g = std::stoi(name);
        if (g > c.ngroups)
          ReError("invalid group reference " + std::to_string(g),
                  static_cast<int64_t>(i + 3));
      } else {
        g = group_by_name(name);
      }
      flush();
      t.parts.emplace_back(Str(), g);
      i = close + 1;
    } else if (e >= '1' && e <= '9') {
      int g = e - '0';
      size_t used = 2;
      if (i + 2 < repl.size() &&
          ReIsDigit(static_cast<unsigned char>(repl[i + 2]))) {
        // \12: two digits are a group when it is a valid reference, and an
        // octal escape for \012 style
        if (e <= '3' && i + 3 < repl.size() && repl[i + 2] >= '0' &&
            repl[i + 2] <= '7' && repl[i + 3] >= '0' && repl[i + 3] <= '7') {
          const int oct =
              (e - '0') * 64 + (repl[i + 2] - '0') * 8 + (repl[i + 3] - '0');
          lit.push_back(static_cast<char>(oct));
          i += 4;
          continue;
        }
        g = g * 10 + (repl[i + 2] - '0');
        used = 3;
      }
      if (g > c.ngroups)
        ReError("invalid group reference " + std::to_string(g),
                static_cast<int64_t>(i + 1));
      flush();
      t.parts.emplace_back(Str(), g);
      i += used;
    } else if (e == '0') {
      int v = 0;
      size_t j = i + 2;
      int n = 0;
      while (n < 2 && j < repl.size() && repl[j] >= '0' && repl[j] <= '7') {
        v = v * 8 + (repl[j] - '0');
        ++j;
        ++n;
      }
      lit.push_back(static_cast<char>(v));
      i = j;
    } else {
      switch (e) {
        case 'a':
          lit.push_back('\a');
          break;
        case 'b':
          lit.push_back('\b');
          break;
        case 'f':
          lit.push_back('\f');
          break;
        case 'n':
          lit.push_back('\n');
          break;
        case 'r':
          lit.push_back('\r');
          break;
        case 't':
          lit.push_back('\t');
          break;
        case 'v':
          lit.push_back('\v');
          break;
        case '\\':
          lit.push_back('\\');
          break;
        default:
          if (ReIsAlpha(static_cast<unsigned char>(e)))
            ReError(Str("bad escape \\") + e, static_cast<int64_t>(i));
          lit.push_back('\\');
          lit.push_back(e);
      }
      i += 2;
    }
  }
  flush();
  return t;
}

inline std::tuple<Str, int64_t> ReSubn(const RePattern& p, const Str& repl,
                                       const Str& s, int64_t count) {
  const ReTemplate t = ReParseTemplate(*p.c, repl);
  Str out;
  int64_t last = 0, n = 0;
  ReForEach(p, s, count, [&](const std::vector<int64_t>& marks) {
    const int64_t b = marks[0], e = marks[1];
    out.append(s, static_cast<size_t>(last), static_cast<size_t>(b - last));
    for (const auto& [text, g] : t.parts) {
      if (g < 0) {
        out += text;
      } else {
        const int64_t a = marks[static_cast<size_t>(g) * 2],
                      z = marks[static_cast<size_t>(g) * 2 + 1];
        if (a >= 0 && z >= 0)
          out.append(s, static_cast<size_t>(a), static_cast<size_t>(z - a));
      }
    }
    last = e;
    ++n;
  });
  out.append(s, static_cast<size_t>(last), Str::npos);
  return {out, n};
}

template <typename R>
inline R ReSplit(const RePattern& p, const Str& s, int64_t maxsplit) {
  R out;
  int64_t last = 0;
  const int ng = p.c->ngroups;
  ReForEach(p, s, maxsplit, [&](const std::vector<int64_t>& marks) {
    const int64_t b = marks[0], e = marks[1];
    out.vec().push_back(
        s.substr(static_cast<size_t>(last), static_cast<size_t>(b - last)));
    for (int g = 1; g <= ng; ++g) {
      const int64_t a = marks[static_cast<size_t>(g) * 2],
                    z = marks[static_cast<size_t>(g) * 2 + 1];
      if constexpr (std::is_same_v<R, List<Str>>) {
        (void)a;
        (void)z;
      } else {
        out.vec().push_back(
            a < 0 ? std::optional<Str>()
                  : std::optional<Str>(s.substr(static_cast<size_t>(a),
                                                static_cast<size_t>(z - a))));
      }
    }
    last = e;
  });
  out.vec().push_back(s.substr(static_cast<size_t>(last)));
  return out;
}

inline Str ReEscape(const Str& s) {
  static const std::string special = "()[]{}?*+-|^$\\.&~# \t\n\r\v\f";
  Str out;
  for (char c : s) {
    if (special.find(c) != std::string::npos) out.push_back('\\');
    out.push_back(c);
  }
  return out;
}

// ---- The module's functions (a pattern is a str or a compiled Pattern)

template <typename P>
inline std::optional<ReMatch> ReMatchFn(const P& pat, const Str& s,
                                        int64_t flags) {
  return ReRun(ReGet(pat, flags), s, 0, INT64_MAX, 1);
}
template <typename P>
inline std::optional<ReMatch> ReSearchFn(const P& pat, const Str& s,
                                         int64_t flags) {
  return ReRun(ReGet(pat, flags), s, 0, INT64_MAX, 0);
}
template <typename P>
inline std::optional<ReMatch> ReFullMatchFn(const P& pat, const Str& s,
                                            int64_t flags) {
  return ReRun(ReGet(pat, flags), s, 0, INT64_MAX, 2);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_RE_H_
