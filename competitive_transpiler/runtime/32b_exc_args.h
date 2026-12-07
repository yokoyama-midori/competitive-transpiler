// ---------------------------------------------------------------------------
// e.args (a tuple of ExcArg). It is separate from the exceptions, so that a
// program that does not use it does not need the Union and VTuple.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_32B_EXC_ARGS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_32B_EXC_ARGS_H_
#include "00_prelude.h"
#include "28_optional.h"
#include "32_exceptions.h"
#include "21_vtuple.h"
#include "29_union.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

inline ExcArg ExcArgOf(const PolyValue& a) {
  switch (a.index()) {
    case 1:
      return ScalarUnion::Of<0>(std::get<bool>(a));
    case 2:
      return ScalarUnion::Of<2>(std::get<int64_t>(a));
    case 3:
      return ScalarUnion::Of<1>(std::get<double>(a));
    case 4:
      return ScalarUnion::Of<3>(std::get<Str>(a));
    default:
      return std::nullopt;
  }
}

inline VTuple<ExcArg> ExcArgs(const PyException& e) {
  std::vector<ExcArg> out;
  if (e.args.empty() && e.has_text &&
      !e.text.empty()) {  // an exception raised by the runtime: (message,)
    out.push_back(ScalarUnion::Of<3>(Str(e.text)));
  }
  for (const auto& a : e.args) out.push_back(ExcArgOf(a));
  return VTuple<ExcArg>(std::move(out));
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_32B_EXC_ARGS_H_
