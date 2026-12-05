// ---------------------------------------------------------------------------
// Exceptions. A Python exception is a C++ exception of type PyException: the
// name of its Python type and its args. The runtime raises them with
// Fatal(type, message); a `raise` statement raises one with the given args.

// An exception argument (args[i]): ArgV turns a value into a PolyValue. A Union
// is accepted by its member v.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_32_EXCEPTIONS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_32_EXCEPTIONS_H_
#include "00_prelude.h"
#include "06_to_str.h"
#include "10_iter_helpers.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

inline PolyValue ArgV(NoneType) { return NoneType{}; }
inline PolyValue ArgV(bool x) { return x; }
inline PolyValue ArgV(int64_t x) { return x; }
inline PolyValue ArgV(double x) { return x; }
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline PolyValue ArgV(const Int& x) {
  return IdxOf(x);
}  // 64 ビットを超える整数は、OverflowError
#endif
inline PolyValue ArgV(const Str& s) { return s; }
inline PolyValue ArgV(const char* s) { return Str(s); }
inline PolyValue ArgV(const Bool8& x) { return static_cast<bool>(x); }
template <typename T, typename = std::enable_if_t<std::is_integral_v<T> &&
                                                  !std::is_same_v<T, bool> &&
                                                  !std::is_same_v<T, int64_t>>>
PolyValue ArgV(T x) {
  return static_cast<int64_t>(x);
}
// A Union (it holds a variant in its member v): the value of its arm, if it is
// a bool, int, float or str.
template <typename P>
auto ArgV(const P& p) -> decltype(p.v.index(), PolyValue()) {
  return std::visit(
      [](const auto& x) -> PolyValue {
        using T = std::decay_t<decltype(x)>;
        if constexpr (std::is_arithmetic_v<T> || std::is_same_v<T, Int> ||
                      std::is_same_v<T, Str>) {
          return ArgV(x);
        } else {
          Fatal("TypeError",
                "an exception argument must be a number, a string or None");
        }
      },
      p.v);
}

// An optional (None, or a value): None, or the value of its arm.
template <typename P>
auto ArgV(const std::optional<P>& o) -> decltype(ArgV(*o)) {
  if (!o.has_value()) return NoneType{};
  return ArgV(*o);
}

template <typename K, typename = void>
struct HasArgV : std::false_type {};
template <typename K>
struct HasArgV<K, std::void_t<decltype(ArgV(std::declval<const K&>()))>>
    : std::true_type {};

inline std::string ArgToStr(const PolyValue& v) {
  switch (v.index()) {
    case 0:
      return "None";
    case 1:
      return std::get<bool>(v) ? "True" : "False";
    case 2:
      return ToStr(std::get<int64_t>(v));
    case 3:
      return ToStr(std::get<double>(v));
    default:
      return std::get<Str>(v);
  }
}
inline std::string ArgRepr(const PolyValue& v) {
  return v.index() == 4 ? Repr(std::get<Str>(v)) : ArgToStr(v);
}

inline std::unordered_map<std::string, std::string>& ExcParents();

struct PyException {
  std::string type;
  std::vector<PolyValue> args;
  std::string text;  // str(e) of an exception raised inside the runtime (its
                     // message is already formatted)
  bool has_text = false;
  std::shared_ptr<void> object;  // the object of a user-defined exception class
  std::function<std::string()>
      str_fn;  // str(e) of such an object (its __str__)

  PyException() = default;
  PyException(std::string t, std::vector<PolyValue> a)
      : type(std::move(t)), args(std::move(a)) {}

  // str(e): the message for one argument, the tuple of the arguments for
  // several, "" for none.
  std::string Str() const {
    if (str_fn) return str_fn();
    if (has_text) return text;
    if (args.size() == 2) {
      std::string current = type;
      const auto& parents = ExcParents();
      while (current != "OSError") {
        auto it = parents.find(current);
        if (it == parents.end()) break;
        current = it->second;
      }
      if (current == "OSError")
        return "[Errno " + ArgToStr(args[0]) + "] " + ArgToStr(args[1]);
    }
    if (args.empty()) return "";
    if (args.size() == 1)
      return type == "KeyError" ? ArgRepr(args[0]) : ArgToStr(args[0]);
    std::string out = "(";
    for (size_t i = 0; i < args.size(); ++i)
      out += (i ? ", " : "") + ArgRepr(args[i]);
    return out + ")";
  }
};

inline std::unordered_map<std::string, std::string>& ExcParents() {
  static std::unordered_map<std::string, std::string> parents = {
      {"Exception", "BaseException"},
      {"SystemExit", "BaseException"},
      {"KeyboardInterrupt", "BaseException"},
      {"GeneratorExit", "BaseException"},
      {"ArithmeticError", "Exception"},
      {"ZeroDivisionError", "ArithmeticError"},
      {"OverflowError", "ArithmeticError"},
      {"FloatingPointError", "ArithmeticError"},
      {"AssertionError", "Exception"},
      {"AttributeError", "Exception"},
      {"BufferError", "Exception"},
      {"EOFError", "Exception"},
      {"ImportError", "Exception"},
      {"ModuleNotFoundError", "ImportError"},
      {"LookupError", "Exception"},
      {"IndexError", "LookupError"},
      {"KeyError", "LookupError"},
      {"MemoryError", "Exception"},
      {"NameError", "Exception"},
      {"UnboundLocalError", "NameError"},
      {"OSError", "Exception"},
      {"UnsupportedOperation", "OSError"},
      {"FileNotFoundError", "OSError"},
      {"PermissionError", "OSError"},
      {"IsADirectoryError", "OSError"},
      {"NotADirectoryError", "OSError"},
      {"FileExistsError", "OSError"},
      {"InterruptedError", "OSError"},
      {"ConnectionError", "OSError"},
      {"BrokenPipeError", "ConnectionError"},
      {"ReferenceError", "Exception"},
      {"RuntimeError", "Exception"},
      {"NotImplementedError", "RuntimeError"},
      {"RecursionError", "RuntimeError"},
      {"StopIteration", "Exception"},
      {"SyntaxError", "Exception"},
      {"SystemError", "Exception"},
      {"TypeError", "Exception"},
      {"ValueError", "Exception"},
      {"UnicodeError", "ValueError"},
      {"UnicodeDecodeError", "UnicodeError"},
      {"UnicodeEncodeError", "UnicodeError"}};
  return parents;
}

// Registers a user-defined exception class (its parent is a builtin exception
// or another user-defined class).
inline void ExcRegister(const char* name, const char* parent) {
  ExcParents()[name] = parent;
}

// Whether the exception's type is `name` or a subclass of it.
inline bool ExcMatches(const PyException& e, const char* name) {
  const auto& parents = ExcParents();
  std::string t = e.type;
  while (true) {
    if (t == name) return true;
    if (t == "UnsupportedOperation" && std::string(name) == "ValueError")
      return true;
    auto it = parents.find(t);
    if (it == parents.end()) return false;
    t = it->second;
  }
}

// An exception nothing caught: print "<type>: <message>" and end with status 1,
// like Python.
[[noreturn]] inline void ReportUncaught(const PyException& e) {
  std::fflush(stdout);
  const std::string message = e.Str();
  const char* type = e.type == "UnsupportedOperation"
                         ? "io.UnsupportedOperation"
                         : e.type.c_str();
  if (message.empty()) {
    std::fprintf(stderr, "%s\n", type);
  } else {
    std::fprintf(stderr, "%s: %s\n", type, message.c_str());
  }
  ExitProcess(1);
}

[[noreturn]] inline void Fatal(const char* type, const std::string& message) {
  PyException e(type, message.empty()
                          ? std::vector<PolyValue>()
                          : std::vector<PolyValue>{PolyValue(Str(message))});
  e.text = message;
  e.has_text = true;
  throw e;
}

// math domain errors (used by the math file and by Poly)
[[noreturn]] inline void DomainError() {
  Fatal("ValueError", "math domain error");
}

inline double MathPow(double x, double y) {
  if (x == 0.0 && y < 0) DomainError();
  if (x < 0 && std::isfinite(y) && y != std::floor(y)) DomainError();
  return std::pow(x, y);
}

// The `finally` clause of a try statement: its body runs when the enclosing
// block is left, however that happens (falling off the end, return, break,
// continue, or an exception).
class Finally {
 public:
  explicit Finally(std::function<void()> body) : body_(std::move(body)) {}
  Finally(const Finally&) = delete;
  Finally& operator=(const Finally&) = delete;
  ~Finally() noexcept(false) { body_(); }

 private:
  std::function<void()> body_;
};

template <typename K>
[[noreturn]] void RaiseKeyError(const K& key) {
  PyException e("KeyError", {});
  if constexpr (HasArgV<K>::value) {
    e.args = {ArgV(key)};
  } else {  // a key that is not a Poly value (a tuple, ...): only the message
            // is kept
    e.args = {PolyValue(Str(Repr(key)))};
    e.text = Repr(key);
    e.has_text = true;
  }
  throw e;
}

// Raising an object of a user-defined exception class: its args and its __str__
// travel with the exception.
template <typename T>
PyException ExcFromObject(const char* name, const std::shared_ptr<T>& obj) {
  PyException e(name, {});
  for (const auto& a : obj->args.vec())
    e.args.push_back(ArgV(a));  // obj->args is a VTuple<Poly>
  e.object = obj;
  e.str_fn = [obj]() { return ObjToStr(obj); };
  return e;
}

// The default str() and repr() of an exception object: from its args.
template <typename Tuple>
std::string ExcArgsStr(const Tuple& args) {
  PyException e("", {});
  for (const auto& a : args.vec()) e.args.push_back(ArgV(a));
  return e.Str();
}
template <typename Tuple>
std::string ExcArgsRepr(const char* name, const Tuple& args) {
  std::string out = std::string(name) + "(";
  for (size_t i = 0; i < args.vec().size(); ++i)
    out += (i ? ", " : "") + ArgRepr(ArgV(args.vec()[i]));
  return out + ")";
}

inline std::string ToStr(const PyException& e) { return e.Str(); }
inline std::string Repr(const PyException& e) {
  std::string out = e.type + "(";
  for (size_t i = 0; i < e.args.size(); ++i)
    out += (i ? ", " : "") + ArgRepr(e.args[i]);
  return out + ")";
}

// t[i] for a tuple and an index known only at run time. R is the common type of
// the elements.
template <typename R, typename... Ts>
R TupleAt(const std::tuple<Ts...>& t, Idx i_) {
  int64_t i = i_;
  constexpr int64_t n = sizeof...(Ts);
  if (i < 0) i += n;
  if (i < 0 || i >= n) Fatal("IndexError", "tuple index out of range");
  R result{};
  int64_t k = 0;
  std::apply(
      [&](const auto&... xs) { ((k++ == i ? (result = R(xs), 0) : 0), ...); },
      t);
  return result;
}

// Objects of user-defined classes (std::shared_ptr; null is None).
template <typename T>
std::string ToStr(const std::shared_ptr<T>& value) {
  return value ? ObjToStr(value) : std::string("None");
}

template <typename T>
std::string Repr(const std::shared_ptr<T>& value) {
  return value ? ObjRepr(value) : std::string("None");
}

template <typename T>
bool Truth(const std::shared_ptr<T>& value) {
  return value != nullptr;
}

// obj.attr / obj.method(): None has no attributes.
template <typename T>
T& Ref(const std::shared_ptr<T>& p, const char* attr) {
  if (!p)
    Fatal("AttributeError",
          std::string("'NoneType' object has no attribute '") + attr + "'");
  return *p;
}

template <typename T>
const std::shared_ptr<T>& NotNone(const std::shared_ptr<T>& p,
                                  const char* attr) {
  if (!p)
    Fatal("AttributeError",
          std::string("'NoneType' object has no attribute '") + attr + "'");
  return p;
}

// Attribute access on a value that is always None.
inline int64_t NoneAttr(const char* attr) {
  Fatal("AttributeError",
        std::string("'NoneType' object has no attribute '") + attr + "'");
}

// A binary operation whose operand is always None: both operands are evaluated,
// then a TypeError is raised.
template <typename A, typename B>
int64_t OperandError(const A&, const B&, const Str& message) {
  Fatal("TypeError", message);
}

// list(obj) / for x in obj, for a class with __iter__ (the class defines
// ObjIter).
template <typename T>
auto AsList(const std::shared_ptr<T>& p) -> decltype(ObjIter(p)) {
  return ObjIter(p);
}

inline std::string HexAddr(const void* p) {
  char buffer[32];
  std::snprintf(
      buffer, sizeof buffer, "%llx",
      static_cast<unsigned long long>(reinterpret_cast<uintptr_t>(p)));
  return buffer;
}

// Runs fn on a large stack, so that deep recursion works after
// sys.setrecursionlimit().
inline void RunWithLargeStack(void (*fn)()) {
  static ucontext_t main_context;
  static ucontext_t run_context;
  static void (*target)();
  static std::exception_ptr
      raised;  // an exception cannot leave the entry function of the context
  constexpr size_t kStackBytes = size_t{1} << 30;
  void* stack =
      mmap(nullptr, kStackBytes, PROT_READ | PROT_WRITE,
           MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_STACK, -1, 0);
  if (stack == MAP_FAILED) {
    fn();
    return;
  }
  target = fn;
  getcontext(&run_context);
  run_context.uc_stack.ss_sp = stack;
  run_context.uc_stack.ss_size = kStackBytes;
  run_context.uc_link = &main_context;
  makecontext(
      &run_context,
      [] {
        try {
          target();
        } catch (...) {
          raised = std::current_exception();
        }
      },
      0);
  swapcontext(&main_context, &run_context);
  if (raised) std::rethrow_exception(raised);
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_32_EXCEPTIONS_H_
