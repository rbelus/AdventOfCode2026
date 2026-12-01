# Advent of Code — C++ & Python (2026, and any past year)

This year marks a heavy shift in our programming habits, with AI being everywhere and better than me at coding.
So I'll focus on the puzzles to solve them as usual the human way, but I have made some use of Claude to create an easy environment config for Python & C++ (and other languages if desired...).
Clearly the goal here is to test if I have still some brains left after heavy usage of AI the past few months, yet to benefit from it for some easy tooling.
I already make some tools like this in my day-to-day jobs so I'll focus on what I can't usually do : algorithm and puzzles.

Here's hoping only the first setup commit will be assisted by an agent !

In case someone wants to use the GUI shipped here, here are some Claude provided instructions.
GUI is based on Python 3.11 + PySide6.

## Setup (once)
Put your adventofcode.com `session` cookie in `.aoc_session` (gitignored) or the `AOC_SESSION` env var.
The default year and the languages live in [aoc.json](aoc.json) (read by both CMake and the dashboard).

Layout: `days/<year>/dayNN/`. Any year from 2015 works: **25 days before 2025, 12 days from 2025 on**.

## Dashboard
Double-click **`Dashboard.pyw`** in Explorer (runs with Python 3.11's `pythonw.exe`, no console window), or:
```sh
python tools/dashboard        # needs PySide6
```
Pick a year; the table lists its unlocked days (plus the next one with a countdown) with title, stars and
per-language status for parts 1/2 (✓ matches the accepted answer, ✗ wrong, ? no answer known yet, todo, error).
Per day: prepare, build/run each language (on `input.txt` or `example.txt`), puzzle summary and full
text, your notes (`notes.md`), example editor, accepted answers. **Languages…** adds/plans languages.

The dashboard never talks to the network itself; Prepare / Refresh run the cmake commands below.

## Prepare a day (CLI)
```sh
cmake --preset default -DDAY=2                            # default year: days/2026/day02 + input & puzzle page
cmake --preset default -DYEAR=2019 -DDAY=25               # a past year
cmake --preset default -DDAY=2 -DAOC_REFRESH_PUZZLE=ON    # re-download the puzzle page only (part 2 text)
```
Request policy:
- requests only happen on an explicit `-DDAY=N` (one-shot, like `YEAR`: cleared from the cache before anything runs),
- per day, at most 1 request for `input.txt` and 1 for `puzzle.html`, then cached forever,
- nothing is requested before the puzzle unlocks (05:00 UTC), and failures are never retried automatically,
- only the explicit refresh above re-downloads the puzzle page; the input is never re-downloaded.

## Build & run (CLI)
C++ targets are named `aoc<year>_dayNN`.
```sh
cmake --build --preset default                         # all days, all years
cmake --build build --target run_aoc2026_day02         # C++ then Python on input.txt
cmake --build build --target run_aoc2026_day02_cpp     # or run_aoc2026_day02_py
build/aoc2026_day02 ex          # C++ on example.txt (or pass any file path)
python days/2026/day02/day02.py ex
```

## Adding a language
Languages… → Add language → fill the run (and optional build) command → Create missing templates →
edit `cmake/templates/day<ext>.in` → check Active. Prepare (or "Generate missing files") on a day creates
its source without any request when input and puzzle are cached. Solutions must print
`Part 1: <answer> (<ms> ms)` lines so the dashboard can read them.

## Shared utils
- C++: `common/cpp/include/aoc/utils.hpp` — `read_input`, `lines`, `blocks`, `split`, `ints`, `Vec2`, `Grid`, `DIRS4/8`, `run`.
- Python: `common/python/aoc/__init__.py` — same API.
