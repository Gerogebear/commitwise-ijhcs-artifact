#pragma once

#include <vector>

#include "task.hpp"

namespace planner {

class TaskStore {
public:
    TaskStore();

    const std::vector<Task>& all_tasks() const;
    std::vector<Task> active_tasks() const;
    std::vector<Task> archived_tasks() const;

    bool contains_id(int id) const;
    bool contains_active_id(int id) const;
    bool archive_task(int id);
    bool restore_task(int id);

private:
    std::vector<Task> tasks_;
};

}  // namespace planner