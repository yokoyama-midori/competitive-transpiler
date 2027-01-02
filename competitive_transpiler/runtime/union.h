// Check for numeric types (Int counts as numeric with --bigint)
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_UNION_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_UNION_H_
#include <array>
#include <variant>
#include "prelude.h"
#include "containers.h"
#include "iter_helpers.h"
#include "io.h"
#include "str_methods.h"
#include "numbers.h"
#include "to_int.h"
#include "charord.h"
#include "copy.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

// ---------------------------------------------------------------------------
// UnionValue<Ts...>: a value that holds one of several types (a variable that
// holds a list or an int, ...). The containers in an arm are handles, so a list
// that is put in a Union is still shared with its other references. An
// operation on a Union is expanded by the compiler into one statically typed
// piece of code per arm.

template <typename T, typename... Ts>
inline constexpr bool kUniqueArm =
    ((std::is_same_v<T, Ts> ? 1 : 0) + ... + 0) == 1;

template <typename... Ts>
class UnionValue {
 public:
  using V = std::variant<Ts...>;
  V v;
  UnionValue() = default;
  template <typename T,
            std::enable_if_t<kUniqueArm<std::decay_t<T>, Ts...>, int> = 0>
  UnionValue(T&& x) : v(std::forward<T>(x)) {}
  template <size_t K, typename T>
  static UnionValue Of(T&& x) {
    UnionValue u;
    u.v.template emplace<K>(std::forward<T>(x));
    return u;
  }
  size_t index() const { return v.index(); }
};

template <typename T>
struct IsUnionValue : std::false_type {};
template <typename... Ts>
struct IsUnionValue<UnionValue<Ts...>> : std::true_type {};

// Apply the same operation to plain values and active union arms.
template <typename T, typename F>
decltype(auto) VisitValue(const T& x, F&& f) {
  if constexpr (IsUnionValue<T>::value) {
    return std::visit(std::forward<F>(f), x.v);
  } else {
    return f(x);
  }
}

template <typename T, typename... Ts>
T UnionGet(const UnionValue<Ts...>& u) {
  return std::get<T>(u.v);
}

template <typename... Ts>
TextStream TextStreamOf(const UnionValue<Ts...>& u) {
  return std::visit([](const auto& x) -> TextStream { return TextStreamOf(x); },
                    u.v);
}

template <typename T, typename = void>
struct HasTextStreamIdentity : std::false_type {};
template <typename T>
struct HasTextStreamIdentity<
    T, std::void_t<decltype(TextStreamIdentity(std::declval<const T&>()))>>
    : std::true_type {};

template <typename T>
struct HasTextStreamIdentity<std::optional<T>, void>
    : HasTextStreamIdentity<T> {};

template <typename... Ts,
          std::enable_if_t<(HasTextStreamIdentity<Ts>::value && ...), int> = 0>
const void* TextStreamIdentity(const UnionValue<Ts...>& u) {
  return std::visit([](const auto& x) { return TextStreamIdentity(x); }, u.v);
}

template <typename... Ts>
std::string ToStr(const UnionValue<Ts...>& u) {
  return std::visit([](const auto& x) -> std::string { return ToStr(x); }, u.v);
}

template <typename... Ts>
std::string Repr(const UnionValue<Ts...>& u) {
  return std::visit([](const auto& x) -> std::string { return Repr(x); }, u.v);
}

template <typename... Ts>
std::string Format(const UnionValue<Ts...>& u, const std::string& spec) {
  return std::visit(
      [&](const auto& x) -> std::string { return Format(x, spec); }, u.v);
}

template <typename... Ts>
bool Truth(const UnionValue<Ts...>& u) {
  return std::visit([](const auto& x) -> bool { return Truth(x); }, u.v);
}

template <typename T>
struct IsStdTuple : std::false_type {};
template <typename... Ts>
struct IsStdTuple<std::tuple<Ts...>> : std::true_type {};
template <typename T>
struct IsComparedList : std::false_type {};
template <typename T>
struct IsComparedList<List<T>> : std::true_type {};

template <typename A, typename B>
bool AnyEq(const A& a, const B& b);

template <size_t I = 0, typename A, typename B>
bool TupleAnyEq(const A& a, const B& b) {
  if constexpr (I == std::tuple_size_v<A>) {
    return true;
  } else {
    return AnyEq(std::get<I>(a), std::get<I>(b)) && TupleAnyEq<I + 1>(a, b);
  }
}

// Library types can provide overloads for comparisons with other types.
template <typename A, typename B>
bool UnionCrossEq(const A&, const B&) {
  return false;
}
#ifndef COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS
// A complex compares with the other numeric types by value (1+0j == 1).
template <typename T,
          std::enable_if_t<IsNum<T> || std::is_same_v<T, Bool8>, int> = 0>
bool UnionCrossEq(const Complex& a, const T& b) {
  return ComplexEq(a, b);
}
template <typename T,
          std::enable_if_t<IsNum<T> || std::is_same_v<T, Bool8>, int> = 0>
bool UnionCrossEq(const T& a, const Complex& b) {
  return ComplexEq(a, b);
}
#endif  // COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS

// Numbers and tuple elements compare by value, even when their types differ.
template <typename A, typename B>
bool AnyEq(const A& a, const B& b) {
  if constexpr (HasTextStreamIdentity<A>::value &&
                HasTextStreamIdentity<B>::value) {
    return TextStreamIdentity(a) == TextStreamIdentity(b);
  } else if constexpr ((IsNum<A> || std::is_same_v<A, Bool8>) &&
                       (IsNum<B> || std::is_same_v<B, Bool8>)) {
    return a == b;
  } else if constexpr ((std::is_same_v<std::decay_t<A>, Complex> &&
                        (IsNum<B> || std::is_same_v<std::decay_t<B>, Bool8> ||
                         std::is_same_v<std::decay_t<B>, Complex>)) ||
                       (std::is_same_v<std::decay_t<B>, Complex> &&
                        (IsNum<A> || std::is_same_v<std::decay_t<A>, Bool8> ||
                         std::is_same_v<std::decay_t<A>, Complex>))) {
    // Only the numeric types reach ComplexEq, so that comparing a complex
    // with a non-number stays False instead of instantiating ToComplex for
    // an unsupported type.
    return ComplexEq(a, b);
  } else if constexpr (IsStdTuple<A>::value && IsStdTuple<B>::value) {
    if constexpr (std::tuple_size_v<A> != std::tuple_size_v<B>) {
      return false;
    } else {
      return TupleAnyEq(a, b);
    }
  } else if constexpr (IsComparedList<A>::value && IsComparedList<B>::value) {
    if (a.size() != b.size()) return false;
    for (size_t i = 0; i < a.vec().size(); ++i) {
      if (!AnyEq(a.vec()[i], b.vec()[i])) return false;
    }
    return true;
  } else if constexpr (std::is_same_v<A, B>) {
    return a == b;
  } else {
    return UnionCrossEq(a, b);
  }
}

template <typename... Ts, typename X>
bool UnionEq(const UnionValue<Ts...>& u, const X& x) {
  return std::visit([&](const auto& a) { return AnyEq(a, x); }, u.v);
}

template <typename... Ts, typename... Us>
bool UnionEq(const UnionValue<Ts...>& u, const UnionValue<Us...>& w) {
  return std::visit([&](const auto& a) { return UnionEq(w, a); }, u.v);
}

template <typename T>
class VTuple;

template <typename T>
struct UnionHashCheck {
  static void Check(const T&) {}
};
template <typename T>
struct UnionHashCheck<List<T>> {
  static void Check(const List<T>&) {
    Fatal("TypeError", "unhashable type: 'list'");
  }
};
template <typename K, typename V>
struct UnionHashCheck<Dict<K, V>> {
  static void Check(const Dict<K, V>&) {
    Fatal("TypeError", "unhashable type: 'dict'");
  }
};
template <typename T>
struct UnionHashCheck<Set<T>> {
  static void Check(const Set<T>&) {
    Fatal("TypeError", "unhashable type: 'set'");
  }
};
template <typename... Ts>
struct UnionHashCheck<std::tuple<Ts...>> {
  static void Check(const std::tuple<Ts...>& value) {
    std::apply(
        [](const auto&... items) {
          (UnionHashCheck<std::decay_t<decltype(items)>>::Check(items), ...);
        },
        value);
  }
};
template <typename T>
struct UnionHashCheck<VTuple<T>> {
  static void Check(const VTuple<T>& value) {
    for (const auto& item : value.vec()) UnionHashCheck<T>::Check(item);
  }
};

template <typename T>
struct UnionInIsList : std::false_type {};
template <typename T>
struct UnionInIsList<List<T>> : std::true_type {};
template <typename T>
struct UnionInIsDict : std::false_type {};
template <typename K, typename V>
struct UnionInIsDict<Dict<K, V>> : std::true_type {};
template <typename T>
struct UnionInIsSet : std::false_type {};
template <typename T>
struct UnionInIsSet<Set<T>> : std::true_type {};
template <typename T>
struct UnionInIsVTuple : std::false_type {};
template <typename T>
struct UnionInIsVTuple<VTuple<T>> : std::true_type {};
template <typename T>
struct UnionInIsStdTuple : std::false_type {};
template <typename... Ts>
struct UnionInIsStdTuple<std::tuple<Ts...>> : std::true_type {};

template <typename T>
struct UnionInIsBytes {
  using U = std::decay_t<T>;
  static constexpr bool value =
      !std::is_same_v<U, Str> && std::is_base_of_v<Str, U>;
};

template <typename T, typename = void>
struct UnionInHasVec : std::false_type {};
template <typename T>
struct UnionInHasVec<T, std::void_t<decltype(std::declval<const T&>().vec())>>
    : std::true_type {};

template <typename T>
std::string UnionArmName() {
  using U = std::decay_t<T>;
  if constexpr (std::is_same_v<U, bool> || std::is_same_v<U, Bool8>)
    return "bool";
  else if constexpr (IsInt<U> || std::is_same_v<U, Int>)
    return "int";
  else if constexpr (std::is_floating_point_v<U>)
    return "float";
  else if constexpr (std::is_same_v<U, Complex>)
    return "complex";
  else if constexpr (std::is_same_v<U, Str>)
    return "str";
  else if constexpr (UnionInIsBytes<U>::value)
    return "bytes";
  else if constexpr (UnionInIsList<U>::value)
    return "list";
  else if constexpr (UnionInIsDict<U>::value)
    return "dict";
  else if constexpr (UnionInIsSet<U>::value)
    return "set";
  else if constexpr (UnionInIsVTuple<U>::value || UnionInIsStdTuple<U>::value)
    return "tuple";
  else if constexpr (UnionInHasVec<U>::value)
    return "deque";
  else
    return "object";
}

template <typename T, typename F>
bool VisitMember(const T& value, F&& f) {
  return VisitValue(value, std::forward<F>(f));
}

template <typename T, typename F>
bool VisitMember(const std::optional<T>& value, F&& f) {
  if (!value) return f(NoneType{});
  return VisitValue(*value, std::forward<F>(f));
}

template <typename A, typename B>
bool UnionInEq(const A& a, const B& b) {
  return VisitMember(a, [&](const auto& x) {
    return VisitMember(b, [&](const auto& y) { return AnyEq(x, y); });
  });
}

template <typename X, typename C>
bool UnionInVec(const X& value, const C& container) {
  return VisitValue(value, [&](const auto& x) {
    for (const auto& item : container.vec())
      if (UnionInEq(x, item)) return true;
    return false;
  });
}

template <typename X, typename T>
bool UnionInSetValue(const X& value, const Set<T>& set) {
  return VisitValue(value, [&](const auto& key) {
    using Key = std::decay_t<decltype(key)>;
    if constexpr (!UnionInIsSet<Key>::value) {
      UnionHashCheck<Key>::Check(key);
    }
    if constexpr (std::is_same_v<Key, T>) {
      return set.Contains(key);
    } else {
      bool found = false;
      set.ForEach([&](const auto& item) {
        if (!found) found = UnionInEq(key, item);
      });
      return found;
    }
  });
}

template <typename X, typename K, typename V>
bool UnionInDictValue(const X& value, const Dict<K, V>& dict) {
  return VisitValue(value, [&](const auto& key) {
    using Key = std::decay_t<decltype(key)>;
    UnionHashCheck<Key>::Check(key);
    if constexpr (std::is_same_v<Key, K>) {
      return dict.Find(key) != nullptr;
    } else {
      bool found = false;
      dict.ForEach([&](const auto& item) {
        if (!found) found = UnionInEq(key, item.first);
      });
      return found;
    }
  });
}

template <typename X, typename C>
bool UnionIn(const X& value, const C& container) {
  if constexpr (IsUnionValue<C>::value) {
    return VisitValue(container,
                      [&](const auto& c) { return UnionIn(value, c); });
  } else if constexpr (UnionInIsStdTuple<C>::value) {
    return VisitValue(value, [&](const auto& x) {
      return std::apply(
          [&](const auto&... items) { return (UnionInEq(x, items) || ...); },
          container);
    });
  } else if constexpr (UnionInIsList<C>::value || UnionInIsVTuple<C>::value ||
                       UnionInHasVec<C>::value) {
    return UnionInVec(value, container);
  } else if constexpr (UnionInIsSet<C>::value) {
    return UnionInSetValue(value, container);
  } else if constexpr (UnionInIsDict<C>::value) {
    return UnionInDictValue(value, container);
  } else if constexpr (std::is_same_v<C, Str>) {
    return VisitValue(value, [&](const auto& v) -> bool {
      using V = std::decay_t<decltype(v)>;
      if constexpr (std::is_same_v<V, Str>) {
        return container.find(v) != std::string::npos;
      } else {
        Fatal("TypeError",
              "'in <string>' requires string as left operand, not " +
                  UnionArmName<V>());
        return false;
      }
    });
  } else if constexpr (UnionInIsBytes<C>::value) {
    return VisitValue(value, [&](const auto& v) -> bool {
      using V = std::decay_t<decltype(v)>;
      if constexpr (UnionInIsBytes<V>::value) {
        return container.find(v) != std::string::npos;
      } else if constexpr (IsInt<V> || std::is_same_v<V, Bool8>) {
        Idx key = [&]() {
          if constexpr (std::is_same_v<V, Bool8>)
            return Idx(static_cast<int64_t>(static_cast<bool>(v)));
          else if constexpr (std::is_same_v<V, bool>)
            return Idx(static_cast<int64_t>(v));
          else
            return Idx(v);
        }();
        const int64_t byte = static_cast<int64_t>(key);
        if (byte < 0 || byte > 255)
          Fatal("ValueError", "byte must be in range(0, 256)");
        return container.find(static_cast<char>(byte)) != std::string::npos;
      } else {
        Fatal("TypeError", "a bytes-like object is required, not '" +
                               UnionArmName<V>() + "'");
        return false;
      }
    });
  } else {
    Fatal("TypeError",
          "argument of type '" + UnionArmName<C>() + "' is not iterable");
    return false;
  }
}

// A Union as another Union that has all of its arms: map[i] is the index in Dst
// of arm i.
template <typename Dst, size_t K = 0, typename X>
void UnionSetArm(Dst& d, size_t k, const X& x) {
  constexpr size_t n = std::variant_size_v<typename Dst::V>;
  if constexpr (K < n) {
    if (k == K) {
      if constexpr (std::is_constructible_v<
                        std::variant_alternative_t<K, typename Dst::V>,
                        const X&>) {
        d.v.template emplace<K>(x);
      }
    } else {
      UnionSetArm<Dst, K + 1>(d, k, x);
    }
  }
}

template <typename Dst, typename... Ts, size_t N>
Dst UnionConvert(const UnionValue<Ts...>& u, const std::array<size_t, N>& map) {
  Dst d;
  std::visit([&](const auto& x) { UnionSetArm<Dst>(d, map[u.index()], x); },
             u.v);
  return d;
}

template <typename T>
struct IsList : std::false_type {};
template <typename T>
struct IsList<List<T>> : std::true_type {};

template <typename X, typename V, size_t K = 0>
constexpr size_t UnionIndexOf() {
  if constexpr (K >= std::variant_size_v<V>) {
    return K;
  } else if constexpr (std::is_same_v<X, std::variant_alternative_t<K, V>>) {
    return K;
  } else {
    return UnionIndexOf<X, V, K + 1>();
  }
}

// A value that may already be a U (or an optional U), or one of the arms of the
// union U: as a value for a place of type U.
template <typename U, typename X>
auto UnionAdopt(X&& x) {
  using D = std::decay_t<X>;
  if constexpr (std::is_same_v<D, U> || std::is_same_v<D, std::optional<U>>) {
    return D(std::forward<X>(x));
  } else if constexpr (IsUnionValue<D>::value) {
    return std::visit([](const auto& arm) -> U { return UnionAdopt<U>(arm); },
                      x.v);
  } else {
    using Plain = std::conditional_t<std::is_same_v<D, Bool8>, bool, D>;
    return U::template Of<UnionIndexOf<Plain, typename U::V>()>(
        Plain(std::forward<X>(x)));
  }
}

template <typename U>
std::optional<U> UnionOptionalAdopt(NoneType) {
  return std::nullopt;
}

template <typename U, typename X>
std::optional<U> UnionOptionalAdopt(const X& x) {
  return UnionAdopt<U>(x);
}

template <typename U, typename X>
std::optional<U> UnionOptionalAdopt(const std::optional<X>& x) {
  if (!x) return std::nullopt;
  return UnionAdopt<U>(*x);
}

// min/max of a union value and a scalar: compare each arm and keep the chosen
// operand's type in the result union.
template <typename U, typename A, typename B>
U MinUnion(const A& a, const B& b) {
  if constexpr (IsUnionValue<std::decay_t<A>>::value) {
    return std::visit([&](const auto& x) -> U { return x <= b ? U(x) : U(b); },
                      a.v);
  } else if constexpr (IsUnionValue<std::decay_t<B>>::value) {
    return std::visit([&](const auto& y) -> U { return a <= y ? U(a) : U(y); },
                      b.v);
  } else {
    return a <= b ? U(a) : U(b);
  }
}

template <typename U, typename A, typename B>
U MaxUnion(const A& a, const B& b) {
  if constexpr (IsUnionValue<std::decay_t<A>>::value) {
    return std::visit([&](const auto& x) -> U { return x >= b ? U(x) : U(b); },
                      a.v);
  } else if constexpr (IsUnionValue<std::decay_t<B>>::value) {
    return std::visit([&](const auto& y) -> U { return a >= y ? U(a) : U(y); },
                      b.v);
  } else {
    return a >= b ? U(a) : U(b);
  }
}

// An element of one arm's list, as an element of the list of the union of the
// arms' element types.
template <typename E, typename X>
E ElemConvert(const X& x) {
  if constexpr (IsUnionValue<E>::value) {
    if constexpr (IsUnionValue<X>::value) {
      return std::visit(
          [](const auto& arm) -> E { return ElemConvert<E>(arm); }, x.v);
    } else {
      using Plain0 = std::conditional_t<std::is_same_v<X, Bool8>, bool, X>;
      // Integer types other than bool (int64_t, int, etc.) go into the Int
      // arm representing Python int (with --bigint, Int is a distinct type).
      using Plain = std::conditional_t<std::is_integral_v<Plain0> &&
                                           !std::is_same_v<Plain0, bool>,
                                       Int, Plain0>;
      return E::template Of<UnionIndexOf<Plain, typename E::V>()>(Plain(x));
    }
  } else if constexpr (std::is_constructible_v<E, const X&>) {
    return static_cast<E>(x);
  } else if constexpr (TupleConvertTraits<E, X>::value) {
    return ConvertValue<E>(x);
  } else if constexpr (IsTupleTarget<E>::value) {
    Fatal("TypeError", "cannot convert a value to a tuple element type");
  } else {
    return static_cast<E>(x);
  }
}

// Element conversion for AsListTyped: a union target adopts any arm.
template <typename... Ts>
struct ElementCaster<UnionValue<Ts...>> {
  using U = UnionValue<Ts...>;
  template <typename X>
  static U Cast(const X& x) {
    return ElemConvert<U>(x);
  }
};

template <typename T, typename... Ts>
VTuple<T> ToVTupleUnion(const std::tuple<Ts...>& t) {
  std::vector<typename VTuple<T>::Slot> items;
  items.reserve(sizeof...(Ts));
  std::apply(
      [&](const auto&... xs) { (items.push_back(ElemConvert<T>(xs)), ...); },
      t);
  return VTuple<T>(std::move(items));
}

template <typename T>
const char* ArithTypeName() {
  if constexpr (std::is_same_v<T, bool>)
    return "bool";
  else if constexpr (std::is_floating_point_v<T>)
    return "float";
  else if constexpr (std::is_same_v<T, Complex>)
    return "complex";
  else
    return "int";
}

// Iterating over a Union: the elements of the arm that holds the value (a
// number is a TypeError).
template <typename E, typename... Ts>
List<E> UnionToList(const UnionValue<Ts...>& u) {
  return std::visit(
      [](const auto& x) -> List<E> {
        using T = std::decay_t<decltype(x)>;
        if constexpr (IsNum<T>) {
          Fatal("TypeError", std::string("'") + ArithTypeName<T>() +
                                 "' object is not iterable");
        } else if constexpr (std::is_same_v<T, std::tuple<>>) {
          return List<E>();
        } else {
          List<E> out;
          if constexpr (IsList<T>::value) {
            for (const auto& e : x.vec())
              out.vec().push_back(ElemConvert<E>(e));
          } else {
            auto l = AsList(x);
            for (const auto& e : l.vec())
              out.vec().push_back(ElemConvert<E>(e));
          }
          return out;
        }
      },
      u.v);
}

// A Union whose active arm is iterable, converted to a list with elements of
// the requested type.
template <typename T, typename... Ts>
List<T> AsListTyped(const UnionValue<Ts...>& u) {
  return UnionToList<T>(u);
}

// The Python name of the type of a value in an arm (for the messages of the
// comparison).
template <typename T>
std::string ArmTypeName(const T&) {
  return UnionArmName<T>();
}

// Exact ordering of an integer and a double as Python compares them.
inline bool IntLessDouble(int64_t i, double d) {
  if (std::isnan(d)) return false;
  if (d >= 9223372036854775808.0) return true;
  if (d < -9223372036854775808.0) return false;
  const int64_t t = static_cast<int64_t>(d);
  if (i != t) return i < t;
  return d > static_cast<double>(t);
}
inline bool DoubleLessInt(double d, int64_t i) {
  if (std::isnan(d)) return false;
  if (d >= 9223372036854775808.0) return false;
  if (d < -9223372036854775808.0) return true;
  const int64_t t = static_cast<int64_t>(d);
  if (t != i) return t < i;
  return d < static_cast<double>(t);
}

// Numbers compare by value without losing integer precision.
template <typename A, typename B>
bool NumericLess(const A& a, const B& b) {
  using CA = std::decay_t<A>;
  using CB = std::decay_t<B>;
  if constexpr (std::is_same_v<CA, Bool8> || std::is_same_v<CB, Bool8>) {
    if constexpr (std::is_same_v<CA, Bool8> && std::is_same_v<CB, Bool8>) {
      return static_cast<bool>(a) < static_cast<bool>(b);
    } else if constexpr (std::is_same_v<CA, Bool8>) {
      const bool av = static_cast<bool>(a);
      return NumericLess(av, b);
    } else {
      const bool bv = static_cast<bool>(b);
      return NumericLess(a, bv);
    }
  } else if constexpr (std::is_integral_v<CA> && std::is_floating_point_v<CB>) {
    return IntLessDouble(static_cast<int64_t>(a), b);
  } else if constexpr (std::is_floating_point_v<CA> && std::is_integral_v<CB>) {
    return DoubleLessInt(a, static_cast<int64_t>(b));
  } else {
    return a < b;
  }
}

// a < b for values of arms: numbers by value, the same type by its <, anything
// else is a TypeError.
template <typename A, typename B>
bool AnyLess(const A& a, const B& b) {
  if constexpr ((IsNum<A> || std::is_same_v<A, Bool8>) &&
                (IsNum<B> || std::is_same_v<B, Bool8>)) {
    return NumericLess(a, b);
  } else if constexpr (std::is_same_v<A, B>) {
    return a < b;
  } else {
    Fatal("TypeError", "'<' not supported between instances of '" +
                           ArmTypeName(a) + "' and '" + ArmTypeName(b) + "'");
  }
}

// The sequence element and search key can have different sets of arms.
template <
    typename A, typename B,
    std::enable_if_t<IsUnionValue<A>::value || IsUnionValue<B>::value, int> = 0>
bool operator<(const A& a, const B& b) {
  return VisitValue(a, [&](const auto& x) {
    return VisitValue(b, [&](const auto& y) { return AnyLess(x, y); });
  });
}

// Optional[union] == value: None is not equal to any value.
template <typename... Ts, typename X>
bool UnionEq(const std::optional<UnionValue<Ts...>>& o, const X& x) {
  return o.has_value() && UnionEq(*o, x);
}

// A Union used where an int is required (an index, range(), ...): an int or
// bool arm gives its value; any other arm is a TypeError.
template <typename... Ts>
int64_t UnionAsInt(const UnionValue<Ts...>& u, int index) {
  return std::visit(
      [&](const auto& x) -> int64_t {
        using T = std::decay_t<decltype(x)>;
        if constexpr (IsInt<T>) {
          return static_cast<int64_t>(x);
        } else {
          const std::string name = ArmTypeName(x);
          if (index)
            Fatal("TypeError",
                  "list indices must be integers or slices, not " + name);
          Fatal("TypeError",
                "'" + name + "' object cannot be interpreted as an integer");
        }
      },
      u.v);
}

// ---------------------------------------------------------------------------
// Equality and ordering of Union values (as elements that are sorted).
// Hasher is defined in dict.h; Union adds its specialization (as dictionary
// keys and set elements).
template <typename T>
struct Hasher;

template <typename... Ts>
struct Hasher<UnionValue<Ts...>> {
  size_t operator()(const UnionValue<Ts...>& u) const {
    return std::visit(
        [](const auto& x) -> size_t {
          using T = std::decay_t<decltype(x)>;
          // True, 1, 1.0 and 1+0j hash through the same numeric hash.
          using Key =
              std::conditional_t<std::is_same_v<T, bool> || IsInt<T>, Int, T>;
          return Hasher<Key>()(x);
        },
        u.v);
  }
};

template <typename... Ts>
bool operator==(const UnionValue<Ts...>& a, const UnionValue<Ts...>& b) {
  return UnionEq(a, b);
}
template <typename... Ts>
bool operator!=(const UnionValue<Ts...>& a, const UnionValue<Ts...>& b) {
  return !UnionEq(a, b);
}
// A Union and a value that is not the same Union: compared by the value of the
// arm (std::tuple's == compares its elements this way).
template <typename... Ts, typename X,
          typename = std::enable_if_t<!IsUnionValue<X>::value>>
bool operator==(const UnionValue<Ts...>& a, const X& x) {
  return UnionEq(a, x);
}
template <typename... Ts, typename X,
          typename = std::enable_if_t<!IsUnionValue<X>::value>>
bool operator==(const X& x, const UnionValue<Ts...>& a) {
  return UnionEq(a, x);
}
template <typename... Ts, typename X,
          typename = std::enable_if_t<!IsUnionValue<X>::value>>
bool operator!=(const UnionValue<Ts...>& a, const X& x) {
  return !UnionEq(a, x);
}
template <typename... Ts, typename X,
          typename = std::enable_if_t<!IsUnionValue<X>::value>>
bool operator!=(const X& x, const UnionValue<Ts...>& a) {
  return !UnionEq(a, x);
}
template <typename... Ts>
bool operator>(const UnionValue<Ts...>& a, const UnionValue<Ts...>& b) {
  return b < a;
}
template <typename... Ts>
bool operator<=(const UnionValue<Ts...>& a, const UnionValue<Ts...>& b) {
  return !(b < a);
}
template <typename... Ts>
bool operator>=(const UnionValue<Ts...>& a, const UnionValue<Ts...>& b) {
  return !(a < b);
}

// Higher-order calls such as map(ord, values) receive the tagged element.
template <typename... Ts>
Int Ord(const UnionValue<Ts...>& u) {
  return std::visit(
      [](const auto& x) -> Int {
        if constexpr (std::is_same_v<std::decay_t<decltype(x)>, Str>) {
          return Ord(x);
        } else {
          Fatal("TypeError", "ord() expected string of length 1, but " +
                                 ArmTypeName(x) + " found");
        }
      },
      u.v);
}

// type(x).__name__ of the value that a Union holds
template <typename... Ts>
std::string UnionTypeName(const UnionValue<Ts...>& u) {
  return std::visit([](const auto& x) { return ArmTypeName(x); }, u.v);
}

template <typename... Ts>
std::string UnionTypeName(const std::optional<UnionValue<Ts...>>& o) {
  return o.has_value() ? UnionTypeName(*o) : std::string("NoneType");
}

// isinstance(u, T): the value is in one of the arms Ks.
template <size_t... Ks, typename... Ts>
bool UnionIsArm(const UnionValue<Ts...>& u) {
  return ((u.index() == Ks) || ...);
}

// ---------------------------------------------------------------------------
// The arguments of an exception (e.args[i]): None, or a bool, float, int or
// str.

using ScalarUnion =
    UnionValue<bool, double, Int,
               Str>;  // the arms are in the order of the names of their types
using ExcArg = std::optional<ScalarUnion>;

inline ExcArg MakeExcArg(NoneType) { return std::nullopt; }
inline ExcArg MakeExcArg(bool x) { return ScalarUnion::Of<0>(x); }
inline ExcArg MakeExcArg(double x) { return ScalarUnion::Of<1>(x); }
inline ExcArg MakeExcArg(const Int& x) { return ScalarUnion::Of<2>(x); }
inline ExcArg MakeExcArg(const Str& x) { return ScalarUnion::Of<3>(x); }
inline ExcArg MakeExcArg(const char* x) { return ScalarUnion::Of<3>(Str(x)); }
inline ExcArg MakeExcArg(const Bool8& x) {
  return MakeExcArg(static_cast<bool>(x));
}
inline ExcArg MakeExcArg(const ExcArg& x) { return x; }
template <typename T, typename = std::enable_if_t<std::is_integral_v<T> &&
                                                  !std::is_same_v<T, bool> &&
                                                  !std::is_same_v<T, int64_t>>>
ExcArg MakeExcArg(T x) {
  return ScalarUnion::Of<2>(static_cast<int64_t>(x));
}
template <typename T>
ExcArg MakeExcArg(const std::optional<T>& o) {
  return o.has_value() ? MakeExcArg(*o) : ExcArg();
}
template <typename... Ts>
ExcArg MakeExcArg(const UnionValue<Ts...>& u) {
  return std::visit(
      [](const auto& x) -> ExcArg {
        using T = std::decay_t<decltype(x)>;
        if constexpr (IsNum<T> || std::is_same_v<T, Str>) {
          return MakeExcArg(x);
        } else {
          Fatal("TypeError",
                "an exception argument must be a number, a string or None");
        }
      },
      u.v);
}

// ---------------------------------------------------------------------------
// Operations on a list whose elements are Unions (the compiler cannot dispatch
// an element of a list by its arms).

// "".join(list of Union): every element must be a str (TypeError like CPython's
// otherwise).
template <typename... Ts>
List<Str> UnionListAsStr(const List<UnionValue<Ts...>>& xs) {
  List<Str> out;
  const auto& v = xs.vec();
  for (size_t i = 0; i < v.size(); ++i) {
    const Str* s = nullptr;
    std::visit(
        [&](const auto& x) {
          if constexpr (std::is_same_v<std::decay_t<decltype(x)>, Str>) s = &x;
        },
        v[i].v);
    if (s == nullptr) {
      Fatal("TypeError", "sequence item " + std::to_string(i) +
                             ": expected str instance, " + UnionTypeName(v[i]) +
                             " found");
    }
    out.vec().push_back(*s);
  }
  return out;
}

// a + b for the values in two arms: numbers add (an int sum is checked), strs
// concatenate, anything else is a TypeError.
template <typename R, typename A, typename B>
R AnyAdd(const A& a, const B& b) {
  if constexpr ((std::is_same_v<A, Complex> &&
                 (IsNum<B> || std::is_same_v<B, Complex>)) ||
                (std::is_same_v<B, Complex> && IsNum<A>)) {
    return ElemConvert<R>(ComplexAdd(a, b));
  } else if constexpr (IsNum<A> && IsNum<B>) {
    if constexpr (std::is_floating_point_v<A> || std::is_floating_point_v<B>) {
      return ElemConvert<R>(static_cast<double>(a) + static_cast<double>(b));
    } else {
      return ElemConvert<R>(IAdd(static_cast<Int>(a), static_cast<Int>(b)));
    }
  } else if constexpr (std::is_same_v<A, Str> && std::is_same_v<B, Str>) {
    return ElemConvert<R>(Str(a + b));
  } else {
    Fatal("TypeError", "unsupported operand type(s) for +: '" + ArmTypeName(a) +
                           "' and '" + ArmTypeName(b) + "'");
  }
}

// sum(list of Union, start): the sum is a Union R of the types that the
// additions can give.
template <typename R, typename... Ts, typename S>
R SumUnion(const List<UnionValue<Ts...>>& xs, const S& start) {
  R acc = ElemConvert<R>(start);
  for (const auto& x : xs.vec()) {
    acc = VisitValue(acc, [&](const auto& a) -> R {
      return std::visit([&](const auto& b) -> R { return AnyAdd<R>(a, b); },
                        x.v);
    });
  }
  return acc;
}

// sum() over a list of Unions, when sum is used as a function value.
template <typename... Ts>
auto SumOf(const List<UnionValue<Ts...>>& list) {
  using R = std::conditional_t<
      (std::is_same_v<Ts, Complex> || ...), Complex,
      std::conditional_t<(std::is_floating_point_v<Ts> || ...), double, Int>>;
  return SumUnion<R>(list, 0);
}

// A new list (the result of split(), sorted(), ...) passed to a variable that
// holds a list of Unions: the same elements, as Unions.
template <typename E, typename T>
List<E> ToUnionList(const List<T>& xs) {
  List<E> out;
  out.vec().reserve(xs.vec().size());
  for (const auto& x : xs.vec()) out.vec().push_back(ElemConvert<E>(x));
  return out;
}

// t[i] for a tuple whose elements have different types, and an index known only
// at run time: the element as a Union R.
template <typename R, typename... Ts>
R TupleAtUnion(const std::tuple<Ts...>& t, Idx i) {
  constexpr int64_t n = sizeof...(Ts);
  if (i < 0) i += n;
  if (i < 0 || i >= n) Fatal("IndexError", "tuple index out of range");
  R result{};
  int64_t k = 0;
  std::apply(
      [&](const auto&... xs) {
        ((k++ == i ? (result = ElemConvert<R>(xs), 0) : 0), ...);
      },
      t);
  return result;
}

// int(x) on a union: bool, int, float, str, and bytes are converted, and
// other arms raise TypeError.
template <typename... Ts>
Int UnionToInt(const UnionValue<Ts...>& u) {
  return VisitValue(u, [](const auto& x) -> Int {
    using T = std::decay_t<decltype(x)>;
    if constexpr (std::is_same_v<T, bool>) {
      return BoolToInt(x);
    } else if constexpr (IsInt<T>) {
      return IntToInt(x);
    } else if constexpr (std::is_floating_point_v<T>) {
      return FloatToInt(x);
    } else if constexpr (std::is_base_of_v<std::string, T>) {
      return TextToInt(x);
    } else {
      Fatal("TypeError",
            "int() argument must be a string, a bytes-like object or a real "
            "number, not '" +
                ArmTypeName(x) + "'");
    }
  });
}

// Generic conversion for templates whose argument type is not known at the
// call site.
template <typename... Ts>
Int ToInt(const UnionValue<Ts...>& u) {
  return UnionToInt(u);
}

// round(x) when the argument type is only known at the call site (map/filter).
template <typename T>
Int UnionRound(const T& value) {
  return VisitValue(value, [](const auto& x) -> Int {
    using U = std::decay_t<decltype(x)>;
    if constexpr (std::is_same_v<U, bool> || std::is_floating_point_v<U>) {
      return Round(static_cast<double>(x));
    } else if constexpr (IsInt<U>) {
      return static_cast<Int>(x);
    } else {
      Fatal("TypeError",
            "type " + ArmTypeName(x) + " doesn't define __round__ method");
    }
  });
}

template <typename... Ts>
UnionValue<Ts...> ShallowCopy(const UnionValue<Ts...>& u) {
  return std::visit(
      [](const auto& x) -> UnionValue<Ts...> { return ShallowCopy(x); }, u.v);
}

template <typename... Ts>
UnionValue<Ts...> DeepCopy(const UnionValue<Ts...>& u) {
  return std::visit(
      [](const auto& x) -> UnionValue<Ts...> { return DeepCopy(x); }, u.v);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_UNION_H_
