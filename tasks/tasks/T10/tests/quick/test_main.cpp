#include <cstdlib>
#include <iostream>
#include <string>

#include "report.hpp"
#include "scheduler.hpp"
#include "task_store.hpp"

int main() {
    planner::TaskStore store;
    const auto summary = planner::render_summary(planner::sort_by_priority(store.active_tasks()));
    if (summary.find("Open tasks: 3") == std::string::npos) {
        std::cerr << "quick path should still summarize the active working set\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}