#pragma once

#include <string>
#include <vector>

#include "task.hpp"

namespace planner {

std::vector<Task> sort_by_priority(std::vector<Task> tasks);
std::vector<Task> overdue_tasks(const std::vector<Task>& tasks, int today);
std::vector<Task> due_today_or_later(const std::vector<Task>& tasks, int today);
std::string describe_ordering();

}  // namespace planner
