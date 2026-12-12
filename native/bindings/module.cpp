// nanobind module fleetforge._native (docs/15 sections 8 and 10).
#include <nanobind/nanobind.h>
#include <nanobind/stl/string.h>

#include <cstdint>
#include <stdexcept>
#include <string>

#include "fleetforge/engine.hpp"

namespace nb = nanobind;
using namespace nb::literals;  // NOLINT(google-build-using-namespace): nanobind idiom

NB_MODULE(_native, m) {
  m.doc() = "FleetForge native core. Step 36 exposes the version handshake only.";

  m.attr("abi_version") = fleetforge::kAbiVersion;
  m.attr("schema_version") = fleetforge::kSchemaVersion;
  m.attr("simulator_version") = fleetforge::kSimulatorVersion;
  m.attr("catalogue_version") = fleetforge::kCatalogueVersion;

  m.def(
      "versions",
      [] {
        nb::dict out;
        out["simulator"] = fleetforge::kSimulatorVersion;
        out["catalogue"] = fleetforge::kCatalogueVersion;
        out["schema"] = std::to_string(fleetforge::kSchemaVersion);
        out["abi"] = std::to_string(fleetforge::kAbiVersion);
        return out;
      },
      "Version strings the Python package checks before it uses this module.");

  nb::class_<fleetforge::Engine>(m, "NativeEngine", "Native engine facade.")
      .def(nb::init<fleetforge::Config>(), "config"_a)
      .def("tick", &fleetforge::Engine::tick)
      .def("belt_count", [](const fleetforge::Engine& engine) { return engine.config().belt_count; })
      .def("amr_count", [](const fleetforge::Engine& engine) { return engine.config().amr_count; });

  nb::class_<fleetforge::Config>(m, "Config")
      .def(nb::init<>())
      .def_rw("belt_count", &fleetforge::Config::belt_count)
      .def_rw("amr_count", &fleetforge::Config::amr_count);
}
