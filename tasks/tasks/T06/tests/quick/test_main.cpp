#include <cstdlib>
#include <iostream>

#include "scheduler.hpp"
#include "task_store.hpp"

int main() {
    planner::TaskStore store;
    for (const auto& task : planner::overdue_tasks(store.all_tasks(), 10)) {
        if (task.completed) {
            std::cerr << "quick test found a completed task in overdue results\n";
            return EXIT_FAILURE;
        }
    }
    return EXIT_SUCCESS;
}