#include "validator.hpp"

#include <cctype>

namespace planner {

bool is_valid_priority(int priority) { return priority >= 1 && priority <= 5; }

bool is_valid_due_day(int due_day) { return due_day >= 1 && due_day <= 31; }

bool is_valid_title(std::string_view title) {
    std::size_t non_space = 0;
    for (char ch : title) {
        if (!std::isspace(static_cast<unsigned char>(ch))) {
            ++non_space;
        }
    }
    return non_space >= 4;
}

bool can_create_task(const TaskStore& store, int id, int priority, std::string_view title, int due_day) {
    return !store.contains_id(id) && is_valid_priority(priority) && is_valid_due_day(due_day) &&
           is_valid_title(title);
}

}  // namespace planner
