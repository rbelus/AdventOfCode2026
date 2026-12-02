# Advent of Code 2026 - Day 2
# https://adventofcode.com/2026/day/2
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "common" / "python"))
from aoc import *  # noqa: E402,F401,F403

COLOR_TO_POS = {
    "r": 0,
    "o": 1,
    "y": 2,
    "g": 3,
    "b": 4,
    "v": 5
}

class Robot:
    def __init__(self):
        self.pos = 0
        self.color = 0 # like pos % 6 to indicate current color

    def progress(self, color : str):
        """color is a single char matching in COLOR_TO_POS"""
        new_pos = COLOR_TO_POS[color]

        distance = (new_pos - self.color) % 6
        if not distance:
            distance = 6
        self.pos += distance
        self.color = new_pos        
        

def part1(data):
    robot_rock = Robot()

    for c in data:
        robot_rock.progress(c)

    return robot_rock.pos


def part2(data):
    counter = {
        "r": 0,
        "o": 0,
        "y": 0,
        "g": 0,
        "b": 0,
        "v": 0
    }

    for c in data:
        counter[c] += 1

    last_pos = COLOR_TO_POS["r"]
    total_dist = 6 * counter["r"]
    counter.pop("r")

    for c, pos in reversed(counter.items()):
        total_dist += (COLOR_TO_POS[c] - last_pos) % 6
        last_pos = COLOR_TO_POS[c]
        total_dist += 6 * (counter[c] - 1)

    return total_dist


if __name__ == "__main__":
    data = lines(read_input(__file__))[0]

    run("Part 1", lambda: part1(data))
    run("Part 2", lambda: part2(data))
