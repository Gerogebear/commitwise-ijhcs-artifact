#include <cstdlib>
#include <iostream>

#include "scheduler.hpp"
#include "task_store.hpp"

int main() {
    planner::TaskStore store;
    const auto active = store.active_tasks();
    for (const auto& task : active) {
        if (task.completed) {
            std::cerr << "completed tasks should not remain in active_tasks()\n";
            return EXIT_FAILURE;
        }
    }

    const auto ordered = planner::sort_by_priority(active);
    if (ordered.empty() || ordered.front().id != 106) {
        std::cerr << "among same-priority tasks, the earlier due item should come first\n";
        return EXIT_FAILURE;
    }

    return EXIT_SUCCESS;
}