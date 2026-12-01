"""Dashboard data layer: reads local files only. Never touches the network.

All AoC requests go through `cmake -DDAY=N` (see cmake/aoc.cmake).
"""
from __future__ import annotations

import html
import json
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "aoc.json"
TEMPLATE_DIR = ROOT / "cmake" / "templates"
DAYS_DIR = ROOT / "days"


# ---------------------------------------------------------------- config

@dataclass
class Language:
    id: str
    name: str
    ext: str
    comment: str = "//"
    planned: bool = False
    build: list[str] = field(default_factory=list)
    run: list[str] = field(default_factory=list)

    @property
    def template(self) -> Path:
        return TEMPLATE_DIR / f"day{self.ext}.in"

    def to_json(self) -> dict:
        return {"id": self.id, "name": self.name, "ext": self.ext, "comment": self.comment,
                "planned": self.planned, "build": self.build, "run": self.run}


FIRST_YEAR = 2015


def days_in_year(year: int) -> int:
    """Same rule as cmake/aoc.cmake: aoc_days_in_year()."""
    return 25 if year < 2025 else 12


def available_years() -> list[int]:
    """Every AoC year whose first puzzle is already out, newest first."""
    now = datetime.now(timezone.utc)
    last = now.year if now >= unlock_time(now.year, 1) else now.year - 1
    return list(range(last, FIRST_YEAR - 1, -1))


@dataclass
class Config:
    default_year: int
    build_dir: str
    cmake_preset: str
    languages: list[Language]
    raw: dict

    @classmethod
    def load(cls) -> "Config":
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        langs = [Language(**{k: v for k, v in l.items() if k in Language.__dataclass_fields__})
                 for l in raw.get("languages", [])]
        return cls(raw["default_year"], raw.get("build_dir", "build"),
                   raw.get("cmake_preset", "default"), langs, raw)

    def save(self) -> None:
        self.raw["languages"] = [l.to_json() for l in self.languages]
        CONFIG_PATH.write_text(json.dumps(self.raw, indent=2) + "\n", encoding="utf-8")

    @property
    def active_languages(self) -> list[Language]:
        return [l for l in self.languages if not l.planned]

    @property
    def build_path(self) -> Path:
        return ROOT / self.build_dir

    @property
    def results_path(self) -> Path:
        return self.build_path / "aoc_results.json"


def create_template_stub(lang: Language) -> Path:
    """Minimal template for a new language; edit it, then prepare days to generate sources."""
    c = lang.comment or "//"
    lang.template.parent.mkdir(parents=True, exist_ok=True)
    lang.template.write_text(
        f"{c} Advent of Code @AOC_YEAR@ - Day @DAY_NUM@ ({lang.name})\n"
        f"{c} https://adventofcode.com/@AOC_YEAR@/day/@DAY_NUM@\n"
        f"{c} Input path is passed as the first argument.\n"
        f"{c} Print 'Part 1: <answer> (<ms> ms)' and 'Part 2: <answer> (<ms> ms)' for the dashboard.\n",
        encoding="utf-8")
    return lang.template


# ---------------------------------------------------------------- puzzle page

_ARTICLE_RE = re.compile(r'<article class="day-desc">(.*?)</article>', re.S)
_TITLE_RE = re.compile(r"<h2>---\s*Day\s*\d+:\s*(.*?)\s*---</h2>", re.S)
_ANSWER_RE = re.compile(r"Your puzzle answer was <code>(.*?)</code>", re.S)
_P_RE = re.compile(r"<p>(.*?)</p>", re.S)
_TAG_RE = re.compile(r"<[^>]+>")


def strip_tags(s: str) -> str:
    return html.unescape(_TAG_RE.sub("", s)).strip()


@dataclass
class Puzzle:
    title: str
    parts_html: list[str]       # one <article> per unlocked part
    site_answers: list[str]     # accepted answers shown on the page
    fetched_at: datetime

    @classmethod
    def parse(cls, path: Path) -> "Puzzle":
        text = path.read_text(encoding="utf-8", errors="replace")
        m = _TITLE_RE.search(text)
        return cls(
            title=strip_tags(m.group(1)) if m else "",
            parts_html=_ARTICLE_RE.findall(text),
            site_answers=[strip_tags(a) for a in _ANSWER_RE.findall(text)],
            fetched_at=datetime.fromtimestamp(path.stat().st_mtime),
        )

    def summary(self) -> list[str]:
        """Per part: the question (last paragraph), which is where AoC states the task."""
        out = []
        for part in self.parts_html:
            ps = [strip_tags(p) for p in _P_RE.findall(part)]
            ps = [p for p in ps if p]
            out.append(ps[-1] if ps else "")
        return out


# ---------------------------------------------------------------- days

def console_python() -> str:
    """python.exe next to the running interpreter (the dashboard may run under pythonw.exe,
    which is not meant for scripts whose stdout we read)."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and (exe.parent / "python.exe").exists():
        return str(exe.parent / "python.exe")
    return str(exe)


def day_name(n: int) -> str:
    return f"day{n:02d}"


def unlock_time(year: int, day: int) -> datetime:
    return datetime(year, 12, day, 5, 0, tzinfo=timezone.utc)  # midnight EST


@dataclass
class Day:
    year: int
    num: int
    cfg: Config

    @property
    def name(self) -> str:
        return day_name(self.num)

    @property
    def key(self) -> str:
        return f"{self.year}/{self.name}"

    @property
    def target(self) -> str:
        """CMake target name of the C++ executable."""
        return f"aoc{self.year}_{self.name}"

    @property
    def dir(self) -> Path:
        return DAYS_DIR / str(self.year) / self.name

    @property
    def unlock(self) -> datetime:
        return unlock_time(self.year, self.num)

    @property
    def unlocked(self) -> bool:
        return datetime.now(timezone.utc) >= self.unlock

    @property
    def prepared(self) -> bool:
        return self.dir.is_dir()

    @property
    def input_path(self) -> Path:
        return self.dir / "input.txt"

    @property
    def puzzle_path(self) -> Path:
        return self.dir / "puzzle.html"

    @property
    def notes_path(self) -> Path:
        return self.dir / "notes.md"

    @property
    def answers_path(self) -> Path:
        return self.dir / "answers.json"

    @property
    def url(self) -> str:
        return f"https://adventofcode.com/{self.year}/day/{self.num}"

    def source(self, lang: Language) -> Path:
        return self.dir / f"{self.name}{lang.ext}"

    def puzzle(self) -> Puzzle | None:
        return Puzzle.parse(self.puzzle_path) if self.puzzle_path.exists() else None

    def manual_answers(self) -> dict[str, str]:
        if self.answers_path.exists():
            try:
                return {k: str(v) for k, v in json.loads(self.answers_path.read_text()).items()}
            except (ValueError, OSError):
                pass
        return {}

    def save_manual_answers(self, answers: dict[str, str]) -> None:
        answers = {k: v for k, v in answers.items() if v}
        if answers:
            self.answers_path.write_text(json.dumps(answers, indent=2) + "\n")
        elif self.answers_path.exists():
            self.answers_path.unlink()

    def answers(self, puzzle: Puzzle | None = None) -> dict[str, str]:
        """Accepted answers: manual entries win over what the cached puzzle page shows."""
        out: dict[str, str] = {}
        puzzle = puzzle or self.puzzle()
        if puzzle:
            for i, a in enumerate(puzzle.site_answers[:2], start=1):
                out[str(i)] = a
        out.update(self.manual_answers())
        return out

    def command(self, lang: Language, kind: str, input_file: Path | None = None) -> list[str]:
        exe = ".exe" if sys.platform == "win32" else ""
        subs = {
            "year": str(self.year), "day": self.name, "day_num": str(self.num),
            "target": self.target, "day_dir": str(self.dir),
            "source": str(self.source(lang)), "input": str(input_file or self.input_path),
            "build_dir": str(self.cfg.build_path), "exe": exe, "python": console_python(),
            "root": str(ROOT),
        }
        return [arg.format(**subs) for arg in (lang.build if kind == "build" else lang.run)]


# ---------------------------------------------------------------- run results

_PART_RE = re.compile(r"Part\s*(\d)\s*:\s*(.*?)\s+\(([-+.\deE]+)\s*ms\)")


def parse_output(text: str) -> dict[str, dict]:
    out = {}
    for part, value, ms in _PART_RE.findall(text):
        out[part] = {"value": value.strip(), "ms": float(ms)}
    return out


class Results:
    """Last run outputs per day/language, cached in the build dir (regenerable)."""

    def __init__(self, path: Path):
        self.path = path
        try:
            self.data = json.loads(path.read_text())
        except (OSError, ValueError):
            self.data = {}

    def get(self, day: str, lang: str) -> dict:
        return self.data.get(day, {}).get(lang, {})

    def set(self, day: str, lang: str, parts: dict, ok: bool) -> None:
        self.data.setdefault(day, {})[lang] = {
            "parts": parts, "ok": ok, "ran_at": datetime.now().isoformat(timespec="seconds")}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2))


# Cell status for (day, language, part)
NO_SOURCE, NOT_RUN, TODO, UNKNOWN, CORRECT, WRONG, FAILED = (
    "no source", "not run", "todo", "unverified", "correct", "wrong", "failed")


def part_status(day: Day, lang: Language, part: str, results: Results,
                answers: dict[str, str]) -> tuple[str, str]:
    """Returns (status, displayed value)."""
    if not day.source(lang).exists():
        return NO_SOURCE, ""
    res = results.get(day.key, lang.id)
    if not res:
        return NOT_RUN, ""
    p = res.get("parts", {}).get(part)
    if p is None:
        return (FAILED, "") if not res.get("ok") else (TODO, "")
    value, expected = p["value"], answers.get(part)
    if value in ("", "0") and expected != value:  # untouched template
        return TODO, ""
    if expected is not None:
        return (CORRECT if value == expected else WRONG), value
    return UNKNOWN, value
