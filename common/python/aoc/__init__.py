"""Shared Advent of Code helpers (Python 3.7+)."""
import re
import sys
import time
from pathlib import Path
from typing import Callable, Iterator, List, Tuple

Vec2 = Tuple[int, int]

DIRS4 = [(0, -1), (1, 0), (0, 1), (-1, 0)]  # N E S W, y grows downward
DIRS8 = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]


# ---------------------------------------------------------------- input

def input_path(day_file: str) -> Path:
    """No arg -> input.txt ; 'ex'/'example' -> example.txt ; anything else -> that path."""
    day_dir = Path(day_file).resolve().parent
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg in ("ex", "example"):
            return day_dir / "example.txt"
        return Path(arg)
    return day_dir / "input.txt"


def read_input(day_file: str) -> str:
    """Call with __file__ from a day script."""
    return input_path(day_file).read_text(encoding="utf-8").replace("\r", "")


# ---------------------------------------------------------------- strings

def lines(s: str) -> List[str]:
    return s.rstrip("\n").split("\n") if s.strip() else []


def blocks(s: str) -> List[str]:
    return s.strip().split("\n\n")


_INT_RE = re.compile(r"-?\d+")
_UINT_RE = re.compile(r"\d+")


def ints(s: str, allow_negative: bool = True) -> List[int]:
    return [int(m) for m in (_INT_RE if allow_negative else _UINT_RE).findall(s)]


# ---------------------------------------------------------------- grid

class Grid:
    def __init__(self, rows: List[str]):
        self.rows = [list(r) for r in rows]

    @classmethod
    def parse(cls, s: str) -> "Grid":
        return cls(lines(s))

    @property
    def width(self) -> int:
        return len(self.rows[0]) if self.rows else 0

    @property
    def height(self) -> int:
        return len(self.rows)

    def in_bounds(self, p: Vec2) -> bool:
        x, y = p
        return 0 <= y < len(self.rows) and 0 <= x < len(self.rows[y])

    def __getitem__(self, p: Vec2) -> str:
        return self.rows[p[1]][p[0]]

    def __setitem__(self, p: Vec2, c: str) -> None:
        self.rows[p[1]][p[0]] = c

    def get(self, p: Vec2, fallback: str = "") -> str:
        return self[p] if self.in_bounds(p) else fallback

    def find(self, c: str) -> Vec2:
        for y, row in enumerate(self.rows):
            if c in row:
                return row.index(c), y
        return -1, -1

    def cells(self) -> Iterator[Tuple[Vec2, str]]:
        for y, row in enumerate(self.rows):
            for x, c in enumerate(row):
                yield (x, y), c

    def neighbours(self, p: Vec2, dirs=DIRS4) -> Iterator[Vec2]:
        for dx, dy in dirs:
            q = (p[0] + dx, p[1] + dy)
            if self.in_bounds(q):
                yield q

    def __str__(self) -> str:
        return "\n".join("".join(r) for r in self.rows)


# ---------------------------------------------------------------- running

def run(label: str, f: Callable[[], object]) -> object:
    t0 = time.perf_counter()
    result = f()
    ms = (time.perf_counter() - t0) * 1000
    print("[Py ] {}: {}  ({:.3f} ms)".format(label, result, ms))
    return result
