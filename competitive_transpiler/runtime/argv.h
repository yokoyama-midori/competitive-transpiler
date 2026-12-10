// Command-line arguments shared by the generated program and sys.argv.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ARGV_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ARGV_H_

#include "containers.h"
#include "list.h"

namespace pyrt {

inline List<Str>& ArgvStore() {
  static List<Str> argv;
  return argv;
}

inline void SetArgv(int argc, char** argv) {
  for (int i = 0; i < argc; ++i) ArgvStore().vec().push_back(Str(argv[i]));
}

inline List<Str> Argv() { return ArgvStore(); }

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ARGV_H_
