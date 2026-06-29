#include <cstdlib>
#include <iostream>
#include <string>

#include "report.hpp"
#include "scheduler.hpp"
#include "task_store.hpp"

int main() {
    planner::TaskStore store;
    auto tasks = planner::sort_by_priority(store.active_tasks());

    if (tasks.empty()) {
        std::cerr << "expected seeded active tasks\n";
        return EXIT_FAILURE;
    }

    if (tasks.front().priority != 5) {
        std::cerr << "highest priority task should appear first\n";
        return EXIT_FAILURE;
    }

    const auto summary = planner::render_summary(tasks);
    if (summary.find("highest first") == std::string::npos) {
        std::cerr << "summary should describe highest-first ordering\n";
        return EXIT_FAILURE;
    }

    return EXIT_SUCCESS;
}
