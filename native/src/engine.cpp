// Native engine facade (docs/15 section 5). Integers only, no hidden state.
#include "fleetforge/engine.hpp"

#include <stdexcept>

namespace fleetforge {

Engine::Engine(Config config) : config_(config) {
  if (config_.belt_count < kMinBeltCount || config_.belt_count > kMaxBeltCount) {
    throw std::invalid_argument("belt_count outside the supported range");
  }
  if (config_.amr_count < kMinAmrCount || config_.amr_count > kMaxAmrCount) {
    throw std::invalid_argument("amr_count outside the supported range");
  }
}

}  // namespace fleetforge
