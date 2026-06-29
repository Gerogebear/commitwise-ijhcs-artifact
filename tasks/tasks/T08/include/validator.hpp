#pragma once

#include <string_view>

#include "task_store.hpp"

namespace planner {

bool is_valid_priority(int priority);
bool is_valid_due_day(int due_day);
bool is_valid_title(std::string_view title);
bool can_create_task(const TaskStore& store, int id, int priority, std::string_view title, int due_day);

}  // namespace planner
