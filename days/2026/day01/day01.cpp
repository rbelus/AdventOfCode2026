// Advent of Code 2026 - Day 1
// https://adventofcode.com/2026/day/1
#include <aoc/utils.hpp>

using namespace aoc;

namespace {

i64 part1(const std::vector<std::string>& input) {
    (void)input;
    return 0;
}

i64 part2(const std::vector<std::string>& input) {
    (void)input;
    return 0;
}

}  // namespace

int main(int argc, char** argv) {
    const auto input = lines(read_input(argc, argv, AOC_DAY_DIR));
    run("Part 1", [&] { return part1(input); });
    run("Part 2", [&] { return part2(input); });
}
