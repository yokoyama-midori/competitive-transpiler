// ---------------------------------------------------------------------------
// sys

// sys.stdin.readline(): keeps the trailing newline; returns "" at EOF.
// sys.stdin = io.StringIO(s): the standard input becomes the string s.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_26_SYS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_26_SYS_H_
#include "00_prelude.h"
#include "17_str_methods.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

inline void SetStdin(const Str& s) {
  std::cin.rdbuf(new std::stringbuf(
      s, std::ios_base::in));  // (not freed: it lives until the program ends)
  std::cin.clear();
}

inline Str ReadLine() {
  std::string line;
  if (!std::getline(std::cin, line)) return "";
  if (!std::cin.eof()) line += '\n';
  return line;
}

// sys.stdin.read()
inline Str ReadAll() {
  return std::string(std::istreambuf_iterator<char>(std::cin),
                     std::istreambuf_iterator<char>());
}

// sys.stdin.readlines()
inline List<Str> ReadLines() {
  List<Str> lines;
  for (;;) {
    Str line = ReadLine();
    if (line.empty()) break;
    lines.vec().push_back(line);
  }
  return lines;
}

// sys.stdout.write(s)
inline int64_t Write(const Str& s) {
  Out(s);
  return static_cast<int64_t>(s.size());
}

inline void Flush() { std::fflush(stdout); }
inline void FlushErr() { std::fflush(stderr); }

inline void FlushIf(bool condition) {
  if (condition) std::fflush(stdout);
}

// sys.stderr.write(s)
inline int64_t WriteErr(const Str& s) {
  std::fflush(stdout);
  std::fwrite(s.data(), 1, s.size(), stderr);
  return static_cast<int64_t>(s.size());
}

// sys.setrecursionlimit(n): the depth is limited by the (enlarged) C++ stack,
// so the value itself is ignored.
inline void SetRecursionLimit(Idx) {}

// sys.set_int_max_str_digits(n): integers are 64-bit, so there is no limit.
inline void Nop(Idx) {}

// sys.exit(code)
[[noreturn]] inline void Exit(Idx code_ = 0) {
  const int64_t code = code_;
  if (running_exit_handlers)
    Fatal("SystemExit", code == 0 ? "" : std::to_string(code));
  std::fflush(stdout);
  ExitProcess(static_cast<int>(code & 255));
}

// sys.exit("message"): prints the message to stderr and exits with status 1.
[[noreturn]] inline void ExitMessage(const Str& message) {
  if (running_exit_handlers) Fatal("SystemExit", message);
  std::fflush(stdout);
  std::fprintf(stderr, "%s\n", message.c_str());
  ExitProcess(1);
}

// time.time() / time.perf_counter() / time.monotonic()
inline double Now() {
  return std::chrono::duration<double>(
             std::chrono::system_clock::now().time_since_epoch())
      .count();
}

inline int64_t NowNs() {
  return std::chrono::duration_cast<std::chrono::nanoseconds>(
             std::chrono::system_clock::now().time_since_epoch())
      .count();
}

inline double CpuTime() {
  return static_cast<double>(std::clock()) / CLOCKS_PER_SEC;
}

extern "C" char** environ;

// os.environ: a snapshot of the environment variables, in the order the process
// has them.
inline Dict<Str, Str> Environ() {
  Dict<Str, Str> result;
  for (char** p = environ; p != nullptr && *p != nullptr; ++p) {
    const Str entry(*p);
    const size_t eq = entry.find('=');
    if (eq == Str::npos || eq == 0) continue;
    SetItem(result, entry.substr(0, eq), entry.substr(eq + 1));
  }
  return result;
}

// os.getenv(key): None when the variable is not set.
inline std::optional<Str> GetEnv(const Str& key) {
  const char* v = std::getenv(key.c_str());
  return v == nullptr ? std::optional<Str>() : std::optional<Str>(Str(v));
}

// os.getenv(key, default): the value, or the default when the variable is not
// set.
template <typename R, typename D>
R GetEnvOr(const Str& key, const D& fallback) {
  const char* v = std::getenv(key.c_str());
  return v == nullptr ? R(fallback) : R(Str(v));
}

// os.path.exists / isfile / isdir (mode: 0, 1, 2).
inline bool PathExists(const Str& path, int mode) {
  struct stat st;
  if (stat(path.c_str(), &st) != 0) return false;
  return mode == 0 || (mode == 1 ? S_ISREG(st.st_mode) : S_ISDIR(st.st_mode));
}

inline void Sleep(double seconds) {
  if (seconds < 0) Fatal("ValueError", "sleep length must be non-negative");
  struct timespec ts;
  ts.tv_sec = static_cast<time_t>(seconds);
  ts.tv_nsec =
      static_cast<long>((seconds - static_cast<double>(ts.tv_sec)) * 1e9);
  nanosleep(&ts, nullptr);
}

// sys.argv: 実行ファイルの名前と、コマンドラインの引数（CPython では、argv[0]
// がスクリプトの名前）。main が SetArgv で渡す。
inline List<Str>& ArgvStore() {
  static List<Str> argv;
  return argv;
}

inline void SetArgv(int argc, char** argv) {
  for (int i = 0; i < argc; ++i) ArgvStore().vec().push_back(Str(argv[i]));
}

inline List<Str> Argv() { return ArgvStore(); }

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_26_SYS_H_
