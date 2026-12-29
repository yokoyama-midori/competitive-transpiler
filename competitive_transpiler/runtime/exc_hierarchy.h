// ---------------------------------------------------------------------------
// exception type hierarchy (isinstance/except matching)
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_EXC_HIERARCHY_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_EXC_HIERARCHY_H_
#include <unordered_map>
#include "prelude.h"
#include "exceptions.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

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

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_EXC_HIERARCHY_H_
