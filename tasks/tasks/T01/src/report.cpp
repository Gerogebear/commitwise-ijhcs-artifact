#include "report.hpp"

#include <sstream>

#include "scheduler.hpp"

namespace planner {

std::string render_summary(const std::vector<Task>& tasks) {
    std::ostringstream output;
    output << describe_ordering() << '\n';
    output << "Open tasks: " << tasks.size() << '\n';

    std::size_t high_priority = 0;
    for (const auto& task : tasks) {
        if (task.priority >= 4) {
            ++high_priority;
        }
    }
    output << "High priority: " << high_priority;
    return output.str();
}

std::string render_task_table(const std::vector<Task>& tasks) {
    std::ostringstream output;
    for (const auto& task : tasks) {
        output << "#" << task.id << " | " << task.title << " | P" << task.priority << " | due " << task.due_day
               << '\n';
    }
    return output.str();
}

}  // namespace planner
