#include <cstdlib>
#include <iostream>

#include "scheduler.hpp"
#include "task_store.hpp"

int main() {
    planner::TaskStore store;

    for (const auto& task : store.active_tasks()) {
        if (task.completed) {
            std::cerr << "completed task should not remain in active view\n";
            return EXIT_FAILURE;
        }
    }

    for (const auto& task : planner::overdue_tasks(store.all_tasks(), 10)) {
        if (task.completed || task.archived) {
            std::cerr << "overdue view should exclude completed and archived tasks\n";
            return EXIT_FAILURE;
        }
    }

    return EXIT_SUCCESS;
}