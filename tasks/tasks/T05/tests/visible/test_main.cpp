#include <cstdlib>
#include <iostream>
#include <string>

#include "report.hpp"
#include "scheduler.hpp"
#include "task_store.hpp"

int main() {
    planner::TaskStore store;
    const auto tasks = planner::sort_by_priority(store.active_tasks());
    const auto summary = planner::render_summary(tasks);
    const auto table = planner::render_task_table(tasks);

    if (summary.find("Open tasks:") == std::string::npos) {
        std::cerr << "summary output should remain stable during refactor\n";
        return EXIT_FAILURE;
    }

    if (table.find("#101") == std::string::npos) {
        std::cerr << "task table should still contain seeded tasks\n";
        return EXIT_FAILURE;
    }

    return EXIT_SUCCESS;
}