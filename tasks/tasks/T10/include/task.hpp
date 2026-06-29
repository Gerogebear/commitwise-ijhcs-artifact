#pragma once

#include <string>

namespace planner {

struct Task {
    int id;
    std::string title;
    int priority;
    int due_day;
    bool archived;
    bool completed;
};

}  // namespace planner
