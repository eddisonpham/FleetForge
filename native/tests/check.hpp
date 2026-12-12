// Minimal assertion harness for the native unit tests (docs/15 section 12).
#pragma once

#include <cstdio>

namespace ff_test {

inline int& failures() {
  static int count = 0;
  return count;
}

inline void report(const char* file, int line, const char* expression) {
  std::fprintf(stderr, "%s:%d: check failed: %s\n", file, line, expression);
  ++failures();
}

inline int summary(const char* suite) {
  if (failures() == 0) {
    std::printf("%s: all checks passed\n", suite);
    return 0;
  }
  std::fprintf(stderr, "%s: %d check(s) failed\n", suite, failures());
  return 1;
}

}  // namespace ff_test

#define FF_CHECK(expression)                                          \
  do {                                                                \
    if (!(expression)) {                                              \
      ::ff_test::report(__FILE__, __LINE__, #expression);             \
    }                                                                 \
  } while (false)
