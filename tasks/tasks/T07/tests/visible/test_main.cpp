#include <cstdlib>
#include <iostream>

#include "validator.hpp"

int main() {
    if (planner::is_valid_title("API")) {
        std::cerr << "visible test still assumes three-letter titles should be rejected\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}