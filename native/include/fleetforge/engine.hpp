// FleetForge native engine facade (docs/15 sections 5 and 8).
// Step 36 provides the version handshake only; the rules arrive in steps 17 to 20.
#pragma once

#include <cstdint>

namespace fleetforge {

// Version strings the Python package checks before it may use this module.
inline constexpr char kSimulatorVersion[] = "0.1.0";
inline constexpr char kCatalogueVersion[] = "1.0.0";
inline constexpr std::int64_t kSchemaVersion = 1;
inline constexpr std::int64_t kAbiVersion = 1;

inline constexpr std::int64_t kMinBeltCount = 1;
inline constexpr std::int64_t kMaxBeltCount = 8;
inline constexpr std::int64_t kMinAmrCount = 1;
inline constexpr std::int64_t kMaxAmrCount = 6;

// Flat engine configuration (docs/15 section 6). Every field is an integer.
struct Config {
  std::int64_t belt_count = 2;
  std::int64_t amr_count = 2;
};

// The engine holds no rules yet: it stores its configuration and the tick number.
class Engine {
 public:
  explicit Engine(Config config);

  [[nodiscard]] Config config() const noexcept { return config_; }
  [[nodiscard]] std::int64_t tick() const noexcept { return tick_; }

 private:
  Config config_;
  std::int64_t tick_ = 0;
};

}  // namespace fleetforge
