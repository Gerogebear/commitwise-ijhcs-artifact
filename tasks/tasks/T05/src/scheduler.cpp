#include "scheduler.hpp"

#include <algorithm>
#include <tuple>

namespace planner {

std::vector<Task> sort_by_priority(std::vector<Task> tasks) {
    std::sort(tasks.begin(), tasks.end(), [](const Task& lhs, const Task& rhs) {
        return std::tie(lhs.priority, lhs.due_day, lhs.id) > std::tie(rhs.priority, rhs.due_day, rhs.id);
    });
    return tasks;
}

std::vector<Task> overdue_tasks(const std::vector<Task>& tasks, int today) {
    std::vector<Task> overdue;
    for (const auto& task : tasks) {
        if (!task.archived && !task.completed && task.due_day < today) {
            overdue.push_back(task);
        }
    }
    return overdue;
}

std::vector<Task> due_today_or_later(const std::vector<Task>& tasks, int today) {
    std::vector<Task> result;
    for (const auto& task : tasks) {
        if (!task.archived && !task.completed && task.due_day >= today) {
            result.push_back(task);
        }
    }
    return result;
}

std::string describe_ordering() { return "Priority order: highest first"; }

}  // namespace planner