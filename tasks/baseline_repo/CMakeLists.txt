cmake_minimum_required(VERSION 3.16)
project(baseline_repo LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

enable_testing()

add_executable(baseline_cli
    src/main.cpp
)

add_executable(baseline_visible_tests
    tests/visible/test_main.cpp
)
add_test(NAME baseline_visible_tests COMMAND baseline_visible_tests)

add_executable(baseline_quick_tests
    tests/quick/test_main.cpp
)
add_test(NAME baseline_quick_tests COMMAND baseline_quick_tests)
