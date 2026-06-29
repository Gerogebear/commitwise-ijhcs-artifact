#include <iostream>

#include "report.hpp"
#include "scheduler.hpp"
#include "task_store.hpp"

int main() {
    planner::TaskStore store;
    auto tasks = planner::sort_by_priority(store.active_tasks());

    std::cout << planner::render_summary(tasks) << "\n\n";
    std::cout << planner::render_task_table(tasks);
    return 0;
}
