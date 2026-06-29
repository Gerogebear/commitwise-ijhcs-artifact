#include <cstdlib>
#include <iostream>

#include "scheduler.hpp"
#include "task_store.hpp"

int main() {
    planner::TaskStore store;
    const auto ordered = planner::sort_by_priority(store.active_tasks());
    if (ordered.empty() || ordered.front().id != 106) {
        std::cerr << "quick check expects the earlier due high-priority task first\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}