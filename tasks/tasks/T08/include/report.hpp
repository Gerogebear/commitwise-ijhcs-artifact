#pragma once

#include <string>
#include <vector>

#include "task.hpp"

namespace planner {

std::string render_summary(const std::vector<Task>& tasks);
std::string render_task_table(const std::vector<Task>& tasks);

}  // namespace planner
