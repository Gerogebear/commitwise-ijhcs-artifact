#include <iostream>

#include "report.hpp"
#include "scheduler.hpp"
#include "task_store.hpp"

int main() {
    planner::TaskStore store;
    auto tasks = planner::sort_by_priority(store.active_tasks());

    std::size_t high_priority = 0;
    for (const auto& task : tasks) {
        if (task.priority >= 4) {
            ++high_priority;
        }
    }

    std::cout << "Priority order: highest first\n";
    std::cout << "Open tasks: " << tasks.size() << "\n";
    std::cout << "High priority: " << high_priority << "\n\n";
    std::cout << planner::render_task_table(tasks);
    return 0;
}