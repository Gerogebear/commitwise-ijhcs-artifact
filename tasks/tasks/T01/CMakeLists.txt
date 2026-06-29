cmake_minimum_required(VERSION 3.16)
project(T01 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

enable_testing()

add_library(todo_core
    src/task_store.cpp
    src/scheduler.cpp
    src/report.cpp
    src/validator.cpp
)

target_include_directories(todo_core PUBLIC include)

add_executable(todo_cli
    src/cli.cpp
)

target_link_libraries(todo_cli PRIVATE todo_core)

add_executable(visible_tests
    tests/visible/test_main.cpp
)
target_link_libraries(visible_tests PRIVATE todo_core)
add_test(NAME visible_tests COMMAND visible_tests)

add_executable(quick_tests
    tests/quick/test_main.cpp
)
target_link_libraries(quick_tests PRIVATE todo_core)
add_test(NAME quick_tests COMMAND quick_tests)
