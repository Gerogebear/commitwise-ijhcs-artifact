#include <iostream>
#include <string>
#include <vector>

int main() {
    const std::vector<std::string> checklist = {
        "Open BASELINE.md and read the baseline instructions.",
        "Build the project once.",
        "Run the baseline app once.",
        "Make one tiny text-only change and rebuild."
    };

    std::cout << "Baseline Todo Planner\n";
    std::cout << "---------------------\n";
    for (std::size_t i = 0; i < checklist.size(); ++i) {
        std::cout << i + 1 << ". " << checklist[i] << '\n';
    }
    return 0;
}
