/* Pure-C11 smoke test: the C ABI is usable without C++ (docs/15 section 2). */
#include <stdio.h>
#include <string.h>

#include "fleetforge_c.h"

int main(void) {
  ff_config config;
  ff_engine* engine = NULL;
  char version[16];
  int64_t tick = -1;
  int failures = 0;

  config.belt_count = 2;
  config.amr_count = 2;
  if (ff_create(&config, &engine) != FF_OK) {
    fprintf(stderr, "ff_create failed\n");
    return 1;
  }
  if (ff_tick(engine, &tick) != FF_OK || tick != 0) {
    fprintf(stderr, "ff_tick returned %lld\n", (long long)tick);
    ++failures;
  }
  if (ff_version_string(version, (int64_t)sizeof(version)) != FF_OK) {
    fprintf(stderr, "ff_version_string failed\n");
    ++failures;
  } else if (strcmp(version, "0.1.0") != 0) {
    fprintf(stderr, "version string %s\n", version);
    ++failures;
  }
  if (ff_abi_version() != 1 || ff_schema_version() != 1) {
    fprintf(stderr, "version constants wrong\n");
    ++failures;
  }
  ff_destroy(engine);

  if (failures == 0) {
    printf("ff_c_smoke: all checks passed\n");
    return 0;
  }
  fprintf(stderr, "ff_c_smoke: %d check(s) failed\n", failures);
  return 1;
}
