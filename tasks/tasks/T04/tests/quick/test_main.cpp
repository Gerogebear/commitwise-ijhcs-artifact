#include <cstdlib>
#include <iostream>
#include <string>

#include "report.hpp"
#include "scheduler.hpp"
#include "task_store.hpp"

int main() {
    planner::TaskStore store;
    const auto summary = planner::render_summary(planner::sort_by_priority(store.active_tasks()));
    if (summary.empty() || summary.find("High priority:") == std::string::npos) {
        std::cerr << "summary should remain readable\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}