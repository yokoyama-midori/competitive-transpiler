// ---------------------------------------------------------------------------
// object attributes that are always None and pointer repr
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_OBJECT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_OBJECT_H_
#include "prelude.h"
#include "exceptions.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

// Attribute access on a value that is always None.
inline int64_t NoneAttr(const char* attr) {
  Fatal("AttributeError",
        std::string("'NoneType' object has no attribute '") + attr + "'");
}

inline std::string HexAddr(const void* p) {
  char buffer[32];
  std::snprintf(
      buffer, sizeof buffer, "%llx",
      static_cast<unsigned long long>(reinterpret_cast<uintptr_t>(p)));
  return buffer;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_OBJECT_H_
