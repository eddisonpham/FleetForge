// Native unit tests: version handshake and configuration validation (T-NAT-1).
#include <cstring>
#include <stdexcept>

#include "check.hpp"
#include "fleetforge/engine.hpp"
#include "fleetforge_c.h"

namespace {

void test_versions_match_package_constants() {
  FF_CHECK(std::strcmp(fleetforge::kSimulatorVersion, "0.1.0") == 0);
  FF_CHECK(std::strcmp(fleetforge::kCatalogueVersion, "1.0.0") == 0);
  FF_CHECK(fleetforge::kSchemaVersion == 1);
  FF_CHECK(fleetforge::kAbiVersion == 1);
}

void test_engine_accepts_a_valid_config() {
  const fleetforge::Engine engine(fleetforge::Config{3, 4});
  FF_CHECK(engine.config().belt_count == 3);
  FF_CHECK(engine.config().amr_count == 4);
  FF_CHECK(engine.tick() == 0);
}

void test_engine_rejects_bad_configs() {
  bool threw = false;
  try {
    const fleetforge::Engine engine(fleetforge::Config{0, 2});
    (void)engine;
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  FF_CHECK(threw);

  threw = false;
  try {
    const fleetforge::Engine engine(fleetforge::Config{2, 7});
    (void)engine;
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  FF_CHECK(threw);
}

void test_c_abi_round_trip() {
  ff_config config{2, 2};
  ff_engine* engine = nullptr;
  FF_CHECK(ff_create(&config, &engine) == FF_OK);
  FF_CHECK(engine != nullptr);

  int64_t tick = -1;
  FF_CHECK(ff_tick(engine, &tick) == FF_OK);
  FF_CHECK(tick == 0);

  int64_t belts = 0;
  FF_CHECK(ff_belt_count(engine, &belts) == FF_OK);
  FF_CHECK(belts == 2);

  char buffer[16];
  FF_CHECK(ff_version_string(buffer, sizeof(buffer)) == FF_OK);
  FF_CHECK(std::strcmp(buffer, "0.1.0") == 0);
  FF_CHECK(ff_version_string(buffer, 3) == FF_BUFFER_TOO_SMALL);
  FF_CHECK(ff_abi_version() == 1);
  FF_CHECK(ff_schema_version() == 1);
  FF_CHECK(std::strcmp(ff_status_name(FF_BUFFER_TOO_SMALL), "FF_BUFFER_TOO_SMALL") == 0);

  ff_destroy(engine);
}

void test_c_abi_rejects_a_bad_config() {
  ff_config config{0, 2};
  ff_engine* engine = nullptr;
  FF_CHECK(ff_create(&config, &engine) == FF_BAD_CONFIG);
  FF_CHECK(engine == nullptr);
  FF_CHECK(ff_create(nullptr, &engine) == FF_BAD_ARGUMENT);
}

}  // namespace

int main() {
  test_versions_match_package_constants();
  test_engine_accepts_a_valid_config();
  test_engine_rejects_bad_configs();
  test_c_abi_round_trip();
  test_c_abi_rejects_a_bad_config();
  return ff_test::summary("ff_tests");
}
