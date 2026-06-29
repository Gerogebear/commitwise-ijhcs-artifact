#include <cstdlib>
#include <iostream>

#include "task_store.hpp"

int main() {
    planner::TaskStore store;
    if (store.active_tasks().size() != 3) {
        std::cerr << "refactor should not change active task count\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}