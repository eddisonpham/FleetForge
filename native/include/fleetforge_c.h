/* FleetForge C ABI (docs/15 sections 2 and 8).
 * Usable from C11 without C++. No exception crosses this boundary: every call
 * returns a status code. Buffers are caller owned and length checked. */
#ifndef FLEETFORGE_C_H
#define FLEETFORGE_C_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum ff_status {
  FF_OK = 0,
  FF_BAD_ARGUMENT = 1,
  FF_BAD_CONFIG = 2,
  FF_INJECTION_REJECTED = 3,
  FF_BUFFER_TOO_SMALL = 4,
  FF_INTERNAL = 5
} ff_status;

typedef struct ff_config {
  int64_t belt_count;
  int64_t amr_count;
} ff_config;

typedef struct ff_engine ff_engine;

/* Lifecycle. ff_create returns FF_BAD_CONFIG for an out-of-range configuration. */
int32_t ff_create(const ff_config* config, ff_engine** out_engine);
void ff_destroy(ff_engine* engine);

/* Versions. The handshake compares these with the Python package constants. */
int64_t ff_abi_version(void);
int64_t ff_schema_version(void);
int32_t ff_version_string(char* buffer, int64_t capacity);

/* Query. */
int32_t ff_tick(const ff_engine* engine, int64_t* out_tick);
int32_t ff_belt_count(const ff_engine* engine, int64_t* out_count);

/* Diagnostics. */
const char* ff_status_name(int32_t status);

#ifdef __cplusplus
}
#endif

#endif /* FLEETFORGE_C_H */
