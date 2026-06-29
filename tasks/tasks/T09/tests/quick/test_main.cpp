#include <cstdlib>
#include <iostream>

#include "validator.hpp"

int main() {
    if (!planner::is_valid_priority(1) || !planner::is_valid_priority(5)) {
        std::cerr << "valid boundaries changed unexpectedly\n";
        return EXIT_FAILURE;
    }
    if (planner::is_valid_priority(0) || planner::is_valid_priority(6)) {
        std::cerr << "invalid boundaries should remain invalid\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}