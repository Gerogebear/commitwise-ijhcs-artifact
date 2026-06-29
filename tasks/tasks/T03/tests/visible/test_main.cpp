#include <cstdlib>
#include <iostream>

#include "task_store.hpp"
#include "validator.hpp"

int main() {
    planner::TaskStore store;

    if (!store.contains_active_id(101)) {
        std::cerr << "active id lookup should find active tasks\n";
        return EXIT_FAILURE;
    }

    if (store.contains_active_id(104)) {
        std::cerr << "archived task should not be treated as active\n";
        return EXIT_FAILURE;
    }

    if (!planner::can_create_task(store, 104, 3, "Reuse archived id", 16)) {
        std::cerr << "archived id should be reusable for a new active task\n";
        return EXIT_FAILURE;
    }

    if (planner::can_create_task(store, 101, 3, "Duplicate active id", 16)) {
        std::cerr << "active id should still be rejected\n";
        return EXIT_FAILURE;
    }

    return EXIT_SUCCESS;
}