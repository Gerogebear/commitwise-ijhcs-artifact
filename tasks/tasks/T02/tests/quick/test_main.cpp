#include <cstdlib>
#include <iostream>
#include <vector>

#include "scheduler.hpp"

int main() {
    const std::vector<planner::Task> tasks = {
        {201, "Finish today item", 3, 10, false, false},
        {202, "Ship tomorrow note", 2, 11, false, false},
    };

    const auto due = planner::due_today_or_later(tasks, 10);
    if (due.empty() || due.front().id != 201) {
        std::cerr << "quick check expects due-today tasks to remain visible\n";
        return EXIT_FAILURE;
    }

    return EXIT_SUCCESS;
}