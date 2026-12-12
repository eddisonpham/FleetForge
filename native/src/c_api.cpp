// C ABI over the native engine (docs/15 sections 2 and 8).
// Every exit path returns a status code; no exception escapes.
#include "fleetforge_c.h"

#include <cstring>
#include <exception>
#include <new>
#include <stdexcept>

#include "fleetforge/engine.hpp"

struct ff_engine {
  fleetforge::Config config;
  std::int64_t tick;
};

namespace {

template <typename Body>
int32_t guarded(Body body) noexcept {
  try {
    body();
    return FF_OK;
  } catch (const std::invalid_argument&) {
    return FF_BAD_CONFIG;
  } catch (const std::bad_alloc&) {
    return FF_INTERNAL;
  } catch (...) {
    return FF_INTERNAL;
  }
}

std::int32_t copy_version(char* buffer, const std::int64_t capacity) {
  if (buffer == nullptr || capacity <= 0) {
    return FF_BAD_ARGUMENT;
  }
  const std::size_t needed = std::strlen(fleetforge::kSimulatorVersion) + 1;
  if (static_cast<std::size_t>(capacity) < needed) {
    return FF_BUFFER_TOO_SMALL;
  }
  std::memcpy(buffer, fleetforge::kSimulatorVersion, needed);
  return FF_OK;
}

}  // namespace

extern "C" {

int32_t ff_create(const ff_config* config, ff_engine** out_engine) {
  if (config == nullptr || out_engine == nullptr) {
    return FF_BAD_ARGUMENT;
  }
  *out_engine = nullptr;
  return guarded([config, out_engine] {
    const fleetforge::Config resolved{config->belt_count, config->amr_count};
    const fleetforge::Engine engine(resolved);
    auto* created = new ff_engine{engine.config(), engine.tick()};
    *out_engine = created;
  });
}

void ff_destroy(ff_engine* engine) { delete engine; }

int64_t ff_abi_version(void) { return fleetforge::kAbiVersion; }

int64_t ff_schema_version(void) { return fleetforge::kSchemaVersion; }

int32_t ff_version_string(char* buffer, int64_t capacity) {
  return copy_version(buffer, capacity);
}

int32_t ff_tick(const ff_engine* engine, int64_t* out_tick) {
  if (engine == nullptr || out_tick == nullptr) {
    return FF_BAD_ARGUMENT;
  }
  *out_tick = engine->tick;
  return FF_OK;
}

int32_t ff_belt_count(const ff_engine* engine, int64_t* out_count) {
  if (engine == nullptr || out_count == nullptr) {
    return FF_BAD_ARGUMENT;
  }
  *out_count = engine->config.belt_count;
  return FF_OK;
}

const char* ff_status_name(int32_t status) {
  switch (status) {
    case FF_OK:
      return "FF_OK";
    case FF_BAD_ARGUMENT:
      return "FF_BAD_ARGUMENT";
    case FF_BAD_CONFIG:
      return "FF_BAD_CONFIG";
    case FF_INJECTION_REJECTED:
      return "FF_INJECTION_REJECTED";
    case FF_BUFFER_TOO_SMALL:
      return "FF_BUFFER_TOO_SMALL";
    case FF_INTERNAL:
      return "FF_INTERNAL";
    default:
      return "FF_UNKNOWN";
  }
}

}  // extern "C"
