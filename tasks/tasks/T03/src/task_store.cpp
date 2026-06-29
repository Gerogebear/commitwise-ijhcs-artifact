#include "task_store.hpp"

#include <algorithm>

namespace planner {

TaskStore::TaskStore()
    : tasks_({
          {101, "Fix release checklist", 5, 12, false, false},
          {102, "Polish sprint summary", 3, 15, false, false},
          {103, "Review parser warnings", 4, 11, false, false},
          {104, "Archive stale snapshot", 1, 9, true, true},
      }) {}

const std::vector<Task>& TaskStore::all_tasks() const { return tasks_; }

std::vector<Task> TaskStore::active_tasks() const {
    std::vector<Task> active;
    for (const auto& task : tasks_) {
        if (!task.archived && !task.completed) {
            active.push_back(task);
        }
    }
    return active;
}

std::vector<Task> TaskStore::archived_tasks() const {
    std::vector<Task> archived;
    for (const auto& task : tasks_) {
        if (task.archived) {
            archived.push_back(task);
        }
    }
    return archived;
}

bool TaskStore::contains_id(int id) const {
    return std::any_of(tasks_.begin(), tasks_.end(), [id](const Task& task) { return task.id == id; });
}

bool TaskStore::contains_active_id(int id) const {
    return std::any_of(tasks_.begin(), tasks_.end(), [id](const Task& task) {
        return task.id == id && !task.archived && !task.completed;
    });
}

bool TaskStore::archive_task(int id) {
    for (auto& task : tasks_) {
        if (task.id == id) {
            task.archived = true;
            task.completed = true;
            return true;
        }
    }
    return false;
}

bool TaskStore::restore_task(int id) {
    for (auto& task : tasks_) {
        if (task.id == id) {
            task.archived = false;
            task.completed = false;
            return true;
        }
    }
    return false;
}

}  // namespace planner