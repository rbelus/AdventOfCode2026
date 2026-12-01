# Advent of Code 2026 - Day 1
# https://adventofcode.com/2026/day/1
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "common" / "python"))
from aoc import *  # noqa: E402,F401,F403

class ID:
    def __init__(self, value):
        self.value: int = value
        self.nb: int = 1

    def incr(self):
        self.nb += 1

def part1(data):
    result = 1
    for id, _ in sorted(input_occurences.items(), key= lambda x: x[1].nb, reverse=True)[:3]:
        result *= id

    return result

def part2(data):
    result = 1
    for id, _ in sorted(input_occurences.items(), key= lambda x: x[1].nb, reverse=False)[:3]:
        result *= id

    return result

if __name__ == "__main__":
    data = lines(read_input(__file__))
    
    input_occurences = {}
    for line in data:
        if input_occurences.get(int(line), None):
            input_occurences[int(line)].incr()
            continue
        input_occurences[int(line)] = ID(int(line))


    run("Part 1", lambda: part1(data))
    run("Part 2", lambda: part2(data))
