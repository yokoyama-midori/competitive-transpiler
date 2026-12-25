// ---------------------------------------------------------------------------
// String conversion (str() and repr())
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_REPR_BASIC_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_REPR_BASIC_H_
#include "prelude.h"
#include "containers.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

std::string ToStr(int64_t value);
std::string ToStr(double value);
std::string ToStr(bool value);
std::string ToStr(const Bool8& value);
std::string ToStr(const std::string& value);
std::string ToStr(const NoneType&);
// Optional values: None or a value of T.
template <typename T>
std::string ToStr(const std::optional<T>& value);
template <typename T>
std::string Repr(const std::optional<T>& value);
// Objects of user-defined classes: the class defines ObjToStr / ObjRepr (found
// by ADL).
template <typename T>
std::string ToStr(const std::shared_ptr<T>& value);
template <typename T>
std::string Repr(const std::shared_ptr<T>& value);

std::string Repr(int64_t value);
std::string Repr(double value);
std::string Repr(bool value);
std::string Repr(const Bool8& value);
std::string Repr(const std::string& value);
std::string Repr(const NoneType&);

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_REPR_BASIC_H_
