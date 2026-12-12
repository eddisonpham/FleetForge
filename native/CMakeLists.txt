# FleetForge native core build (docs/15 section 11).
# Targets: fleetforge_core (static), fleetforge_c (C ABI), _native (module),
# ff_tests (unit tests), ff_c_smoke (pure C program).
cmake_minimum_required(VERSION 3.24)
project(fleetforge_native LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

option(FLEETFORGE_NATIVE "Build the Python extension module" ON)
option(FLEETFORGE_SANITIZE "Build with address and undefined sanitizers" OFF)

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "" FORCE)
endif()

set(FF_WARNINGS "")
if(MSVC)
  set(FF_WARNINGS /W4 /WX /permissive-)
else()
  set(FF_WARNINGS -Wall -Wextra -Werror -Wpedantic)
endif()

set(FF_SANITIZE "")
if(FLEETFORGE_SANITIZE)
  if(MSVC)
    set(FF_SANITIZE /fsanitize=address)
  else()
    set(FF_SANITIZE -fsanitize=address,undefined -fno-omit-frame-pointer)
  endif()
endif()

add_library(fleetforge_core STATIC src/engine.cpp)
target_include_directories(fleetforge_core PUBLIC include)
target_compile_options(fleetforge_core PRIVATE ${FF_WARNINGS} ${FF_SANITIZE})
target_link_options(fleetforge_core PUBLIC ${FF_SANITIZE})

add_library(fleetforge_c STATIC src/c_api.cpp)
target_link_libraries(fleetforge_c PUBLIC fleetforge_core)
target_compile_options(fleetforge_c PRIVATE ${FF_WARNINGS} ${FF_SANITIZE})

add_executable(ff_tests tests/test_versions.cpp)
target_link_libraries(ff_tests PRIVATE fleetforge_c)
target_compile_options(ff_tests PRIVATE ${FF_WARNINGS} ${FF_SANITIZE})

add_executable(ff_c_smoke tests/c_smoke.c)
target_link_libraries(ff_c_smoke PRIVATE fleetforge_c)
target_compile_options(ff_c_smoke PRIVATE ${FF_WARNINGS} ${FF_SANITIZE})

# The module lands next to the build files so the Python bridge can find it.
set(FF_MODULE_OUTPUT_DIR ${CMAKE_BINARY_DIR})

if(FLEETFORGE_NATIVE)
  find_package(Python 3.11 REQUIRED COMPONENTS Interpreter Development.Module)

  if(NOT nanobind_DIR)
    execute_process(
      COMMAND "${Python_EXECUTABLE}" -m nanobind --cmake_dir
      OUTPUT_VARIABLE nanobind_DIR
      OUTPUT_STRIP_TRAILING_WHITESPACE
      ERROR_VARIABLE FF_NANOBIND_ERROR)
    if(NOT nanobind_DIR)
      message(FATAL_ERROR "nanobind not found: ${FF_NANOBIND_ERROR}")
    endif()
  endif()
  find_package(nanobind CONFIG REQUIRED)

  nanobind_add_module(_native bindings/module.cpp)
  target_link_libraries(_native PRIVATE fleetforge_core)
  target_compile_options(_native PRIVATE ${FF_WARNINGS} ${FF_SANITIZE})
  set_target_properties(
    _native PROPERTIES
    LIBRARY_OUTPUT_DIRECTORY ${FF_MODULE_OUTPUT_DIR}
    RUNTIME_OUTPUT_DIRECTORY ${FF_MODULE_OUTPUT_DIR})
endif()

enable_testing()
add_test(NAME ff_tests COMMAND ff_tests)
add_test(NAME ff_c_smoke COMMAND ff_c_smoke)
