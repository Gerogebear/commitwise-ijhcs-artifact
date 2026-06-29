#include <cstdlib>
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

    if (checklist.size() != 4) {
        std::cerr << "expected four baseline checklist items\n";
        return EXIT_FAILURE;
    }

    if (checklist.front().find("BASELINE.md") == std::string::npos) {
        std::cerr << "first checklist item should mention BASELINE.md\n";
        return EXIT_FAILURE;
    }

    return EXIT_SUCCESS;
}
