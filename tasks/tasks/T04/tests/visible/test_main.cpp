#include <cstdlib>
#include <iostream>
#include <string>

#include "report.hpp"
#include "scheduler.hpp"
#include "task_store.hpp"

int main() {
    planner::TaskStore store;
    const auto summary = planner::render_summary(planner::sort_by_priority(store.active_tasks()));
    if (summary.find("Active tasks:") == std::string::npos) {
        std::cerr << "visible test still expects the old 'Active tasks' wording\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}