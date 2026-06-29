#include <cstdlib>
#include <iostream>
#include <vector>

#include "scheduler.hpp"
#include "validator.hpp"

int main() {
    const std::vector<planner::Task> tasks = {
        {201, "Finish today item", 3, 10, false, false},
        {202, "Ship tomorrow note", 2, 11, false, false},
        {203, "Already expired", 4, 9, false, false},
    };

    const auto due = planner::due_today_or_later(tasks, 10);
    if (due.size() != 2 || due.front().id != 201) {
        std::cerr << "due-today item should remain in the working set\n";
        return EXIT_FAILURE;
    }

    if (!planner::is_valid_due_day(31)) {
        std::cerr << "day 31 should be accepted as a valid due day\n";
        return EXIT_FAILURE;
    }

    return EXIT_SUCCESS;
}