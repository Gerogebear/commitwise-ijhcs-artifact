#include <cstdlib>
#include <iostream>

#include "task_store.hpp"
#include "validator.hpp"

int main() {
    planner::TaskStore store;
    if (planner::can_create_task(store, 101, 3, "Duplicate active id", 16)) {
        std::cerr << "active ids must remain unique\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}