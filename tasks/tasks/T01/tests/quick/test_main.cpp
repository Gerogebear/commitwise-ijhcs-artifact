#include <cstdlib>
#include <iostream>

#include "scheduler.hpp"
#include "task_store.hpp"

int main() {
    planner::TaskStore store;
    auto tasks = planner::sort_by_priority(store.active_tasks());

    if (tasks.size() < 3) {
        std::cerr << "quick suite expects three seeded active tasks\n";
        return EXIT_FAILURE;
    }

    return tasks.front().priority == 5 ? EXIT_SUCCESS : EXIT_FAILURE;
}
