#include <cstdlib>
#include <iostream>

#include "validator.hpp"

int main() {
    if (!planner::is_valid_title("API")) {
        std::cerr << "three-letter engineering abbreviations should be accepted\n";
        return EXIT_FAILURE;
    }
    if (planner::is_valid_title("  ")) {
        std::cerr << "blank title should remain invalid\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}