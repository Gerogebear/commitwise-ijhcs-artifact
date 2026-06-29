#include <cstdlib>
#include <iostream>
#include <string>

#include "report.hpp"
#include "scheduler.hpp"
#include "task_store.hpp"
#include "validator.hpp"

int main() {
    planner::TaskStore store;
    const auto tasks = planner::sort_by_priority(store.active_tasks());
    const auto summary = planner::render_summary(tasks);

    if (summary.find("High priority:") == std::string::npos) {
        std::cerr << "summary should still expose the high-priority count\n";
        return EXIT_FAILURE;
    }

    if (!planner::is_valid_priority(1) || !planner::is_valid_priority(5)) {
        std::cerr << "priority boundary should remain valid\n";
        return EXIT_FAILURE;
    }

    return EXIT_SUCCESS;
}