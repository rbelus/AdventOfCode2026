"""Advent of Code dashboard.

    python tools/dashboard        (or double-click Dashboard.pyw at the repo root)

The dashboard itself never makes HTTP requests: "Prepare" and "Refresh puzzle"
run `cmake -DDAY=N`, which owns the (cached, one-shot) downloads.
"""
from __future__ import annotations

import codecs
import json
import shutil
import subprocess
import sys
import threading
import traceback
from dataclasses import dataclass
from datetime import datetime, timezone
from html import escape as esc
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QColor, QDesktopServices, QFontDatabase, QTextCursor
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDockWidget,
    QGroupBox, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QSplitter, QTableWidget,
    QTableWidgetItem, QTabWidget, QTextBrowser, QToolBar, QVBoxLayout, QWidget,
)

import model as m

STATUS_STYLE = {  # status -> (prefix, background)
    m.CORRECT: ("✓ ", QColor(46, 160, 67, 110)),
    m.WRONG: ("✗ ", QColor(218, 54, 51, 110)),
    m.FAILED: ("error", QColor(218, 54, 51, 110)),
    m.UNKNOWN: ("? ", QColor(210, 153, 34, 110)),
    m.TODO: ("todo", None),
    m.NOT_RUN: ("·", None),
    m.NO_SOURCE: ("—", None),
}
MIN_REFRESH_INTERVAL_S = 60  # guard against double-clicking "Refresh puzzle"


# ====================================================================== process queue

@dataclass
class Step:
    title: str
    cmd: list[str]
    cwd: Path
    on_done: Callable[[int, str], None] | None = None


# Without this, every cmake/compiler/python child of a console-less GUI (pythonw) pops a console window.
NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


class ProcessQueue(QObject):
    """Runs external commands one at a time in a worker thread, without blocking the UI."""
    output = Signal(str)
    busy_changed = Signal(bool)
    _chunk = Signal(str)     # worker thread -> UI thread (queued connection)
    _exited = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.steps: list[Step] = []
        self.proc: threading.Thread | None = None   # non-None while a step runs
        self.current: Step | None = None
        self.buf = ""
        self._chunk.connect(self._on_chunk)
        self._exited.connect(self._done)

    def add(self, step: Step, front: bool = False) -> None:
        self.steps.insert(0, step) if front else self.steps.append(step)
        if self.proc is None:
            self.busy_changed.emit(True)
            self._next()

    def _next(self) -> None:
        if not self.steps:
            self.proc = self.current = None
            self.busy_changed.emit(False)
            return
        self.current = step = self.steps.pop(0)
        self.buf = ""
        self.output.emit(f"\n▶ {step.title}\n$ {' '.join(step.cmd)}\n")
        self.proc = threading.Thread(target=self._worker, args=(step,), daemon=True)
        self.proc.start()

    def _worker(self, step: Step) -> None:
        try:
            p = subprocess.Popen(step.cmd, cwd=step.cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
            decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
            for chunk in iter(lambda: p.stdout.read1(4096), b""):
                self._chunk.emit(decoder.decode(chunk).replace("\r\n", "\n"))
            code = p.wait()
        except OSError as e:
            self._chunk.emit(f"Failed to start {step.cmd[0]}: {e}\n")
            code = -1
        self._exited.emit(code)

    def _on_chunk(self, text: str) -> None:
        self.buf += text
        self.output.emit(text)

    def _done(self, code: int) -> None:
        step, buf = self.current, self.buf
        self.output.emit(f"{'✔' if code == 0 else '✘'} {step.title} (exit {code})\n")
        if step.on_done:  # self.proc still set: steps added here are queued, not started
            step.on_done(code, buf)
        self.proc = None
        self._next()


# ====================================================================== languages dialog

class LanguagesDialog(QDialog):
    COLS = ["Active", "Name", "Id", "Ext", "Comment", "Template", "Build command", "Run command"]

    def __init__(self, cfg: m.Config, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle("Languages")
        self.resize(1100, 380)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(
            "Uncheck <b>Active</b> to keep a language as <i>planned</i> (no files generated). "
            "Commands are JSON arrays. Placeholders: {year} {day} {day_num} {target} {day_dir} {source} {input} "
            "{build_dir} {exe} {python} {root}.<br>"
            "A solution must print <code>Part 1: &lt;answer&gt; (&lt;ms&gt; ms)</code> lines. "
            "New sources are generated from <code>cmake/templates/day&lt;ext&gt;.in</code> "
            "when you Prepare a day (no extra request if the input is cached)."))
        self.table = QTableWidget(0, len(self.COLS))
        self.table.setHorizontalHeaderLabels(self.COLS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.table)
        row = QHBoxLayout()
        add = QPushButton("Add language…")
        add.clicked.connect(self.add_language)
        stub = QPushButton("Create missing templates")
        stub.clicked.connect(self.create_templates)
        row.addWidget(add)
        row.addWidget(stub)
        row.addStretch()
        lay.addLayout(row)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.save)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        for lang in cfg.languages:
            self._add_row(lang)

    def _add_row(self, lang: m.Language) -> None:
        r = self.table.rowCount()
        self.table.insertRow(r)
        active = QTableWidgetItem()
        active.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
        active.setCheckState(Qt.CheckState.Unchecked if lang.planned else Qt.CheckState.Checked)
        self.table.setItem(r, 0, active)
        for c, v in enumerate([lang.name, lang.id, lang.ext, lang.comment], start=1):
            self.table.setItem(r, c, QTableWidgetItem(v))
        tpl = QTableWidgetItem("✓" if lang.template.exists() else "missing")
        tpl.setFlags(Qt.ItemFlag.ItemIsEnabled)
        self.table.setItem(r, 5, tpl)
        self.table.setItem(r, 6, QTableWidgetItem(json.dumps(lang.build)))
        self.table.setItem(r, 7, QTableWidgetItem(json.dumps(lang.run)))

    def add_language(self) -> None:
        name, ok = QInputDialog.getText(self, "Add language", "Name (e.g. Rust):")
        if not ok or not name.strip():
            return
        ident = "".join(ch for ch in name.lower() if ch.isalnum()) or "lang"
        self._add_row(m.Language(id=ident, name=name.strip(), ext=f".{ident}", planned=True,
                                 run=["{source}", "{input}"]))

    def _languages(self) -> list[m.Language]:
        out = []
        for r in range(self.table.rowCount()):
            t = lambda c: self.table.item(r, c).text().strip()
            out.append(m.Language(
                id=t(2), name=t(1), ext=t(3) if t(3).startswith(".") else "." + t(3), comment=t(4),
                planned=self.table.item(r, 0).checkState() != Qt.CheckState.Checked,
                build=json.loads(t(6) or "[]"), run=json.loads(t(7) or "[]")))
        return out

    def create_templates(self) -> None:
        try:
            langs = self._languages()
        except ValueError as e:
            QMessageBox.warning(self, "Invalid command", f"Commands must be JSON arrays.\n{e}")
            return
        made = [str(m.create_template_stub(l)) for l in langs if not l.template.exists()]
        for r, l in enumerate(langs):
            self.table.item(r, 5).setText("✓" if l.template.exists() else "missing")
        QMessageBox.information(self, "Templates", "\n".join(made) or "All templates already exist.")

    def save(self) -> None:
        try:
            langs = self._languages()
        except ValueError as e:
            QMessageBox.warning(self, "Invalid command", f"Commands must be JSON arrays.\n{e}")
            return
        ids = [l.id for l in langs]
        if len(set(ids)) != len(ids) or not all(ids):
            QMessageBox.warning(self, "Invalid ids", "Language ids must be unique and non-empty.")
            return
        self.cfg.languages = langs
        self.cfg.save()
        self.accept()


# ====================================================================== main window

class MainWindow(QMainWindow):
    BASE_COLS = ["Day", "Title", "State", "★"]

    def __init__(self):
        super().__init__()
        self.cfg = m.Config.load()
        years = m.available_years()
        self.year = self.cfg.default_year if self.cfg.default_year in years else years[0]
        self.resize(1400, 860)
        self.results = m.Results(self.cfg.results_path)
        self.queue = ProcessQueue(self)
        self.current: m.Day | None = None
        self.row_days: list[int] = []

        self._build_toolbar()
        self._build_log()
        self._build_central()
        self.queue.output.connect(self._log)
        self.queue.busy_changed.connect(self._busy)

        self.reload()
        self.table.selectRow(self._default_row())
        timer = QTimer(self)
        timer.timeout.connect(self.refresh_table)  # unlock countdowns
        timer.start(30_000)

    # ------------------------------------------------------------ layout

    def _build_toolbar(self) -> None:
        tb = QToolBar("Main")
        tb.setMovable(False)
        self.addToolBar(tb)

        tb.addWidget(QLabel(" Year "))
        self.year_combo = QComboBox()
        self.year_combo.setToolTip("(n/N) = days prepared for that year")
        self._fill_year_combo()
        self.year_combo.currentIndexChanged.connect(self._year_changed)
        tb.addWidget(self.year_combo)
        tb.addSeparator()

        def act(text, tip, fn):
            a = QAction(text, self)
            a.setToolTip(tip)
            a.triggered.connect(fn)
            tb.addAction(a)
            return a

        act("Generate (cmake)", "Configure the CMake build (no network)", self.configure)
        act("Build all", "Build every C++ day", self.build_all)
        act("Run all", "Build and run every prepared day of the selected year in every active language",
            self.run_all)
        tb.addSeparator()
        act("Reload", "Rescan files on disk", self.reload)
        act("Languages…", "Add, plan or edit languages", self.edit_languages)
        tb.addSeparator()
        self.busy_label = QLabel("")
        tb.addWidget(self.busy_label)

    def _fill_year_combo(self) -> None:
        self.year_combo.blockSignals(True)
        self.year_combo.clear()
        for y in m.available_years():
            n = len(list((m.DAYS_DIR / str(y)).glob("day*"))) if (m.DAYS_DIR / str(y)).is_dir() else 0
            self.year_combo.addItem(f"{y}  ({n}/{m.days_in_year(y)})" if n else str(y), y)
        self.year_combo.setCurrentIndex(max(0, self.year_combo.findData(self.year)))
        self.year_combo.blockSignals(False)

    def _year_changed(self) -> None:
        self.save_notes(quiet=True)
        self.year = self.year_combo.currentData()
        self.current = None
        self.table.clearSelection()
        self.reload()
        self.table.selectRow(self._default_row())

    def _build_log(self) -> None:
        self.log = QPlainTextEdit(readOnly=True)
        self.log.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.log.setMaximumBlockCount(5000)
        dock = QDockWidget("Output", self)
        dock.setWidget(self.log)
        dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetMovable)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)

    def _build_central(self) -> None:
        split = QSplitter(Qt.Orientation.Horizontal)
        self.setCentralWidget(split)

        self.table = QTableWidget()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        split.addWidget(self.table)

        detail = QWidget()
        v = QVBoxLayout(detail)
        self.title_label = QLabel()
        f = self.title_label.font()
        f.setPointSize(f.pointSize() + 5)
        f.setBold(True)
        self.title_label.setFont(f)
        self.title_label.setWordWrap(True)
        self.info_label = QLabel()
        self.info_label.setWordWrap(True)
        self.info_label.setTextFormat(Qt.TextFormat.RichText)
        v.addWidget(self.title_label)
        v.addWidget(self.info_label)

        row = QHBoxLayout()
        self.prepare_btn = QPushButton("Prepare")
        self.prepare_btn.clicked.connect(self.prepare_day)
        self.refresh_btn = QPushButton("Refresh puzzle text (1 request)")
        self.refresh_btn.setToolTip("Re-download the puzzle page, e.g. to get part 2 after solving part 1")
        self.refresh_btn.clicked.connect(self.refresh_puzzle)
        open_aoc = QPushButton("Open on AoC")
        open_aoc.clicked.connect(lambda: self.current and QDesktopServices.openUrl(QUrl(self.current.url)))
        open_dir = QPushButton("Open folder")
        open_dir.clicked.connect(self.open_folder)
        open_code = QPushButton("Open in VS Code")
        open_code.clicked.connect(self.open_vscode)
        for b in (self.prepare_btn, self.refresh_btn, open_aoc, open_dir, open_code):
            row.addWidget(b)
        row.addStretch()
        v.addLayout(row)

        self.run_row = QHBoxLayout()
        v.addLayout(self.run_row)

        answers = QGroupBox("Accepted answers (auto-filled from the cached puzzle page; edit to override)")
        form = QHBoxLayout(answers)
        self.answer_edits = {}
        for part in ("1", "2"):
            e = QLineEdit()
            e.setPlaceholderText("unknown")
            self.answer_edits[part] = e
            form.addWidget(QLabel(f"Part {part}:"))
            form.addWidget(e)
        save_answers = QPushButton("Save")
        save_answers.clicked.connect(self.save_answers)
        form.addWidget(save_answers)
        v.addWidget(answers)

        self.tabs = QTabWidget()
        self.summary_view = QTextBrowser(openExternalLinks=True)
        self.puzzle_view = QTextBrowser(openExternalLinks=True)
        for view in (self.summary_view, self.puzzle_view):
            view.document().setDefaultStyleSheet(
                "em { font-weight: bold; color: #c9a227; } "
                "code, pre { font-family: Consolas, monospace; } h2 { margin-top: 12px; }")
        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setPlaceholderText("Your own summary / approach for this day (saved to notes.md)")
        self.example_edit = QPlainTextEdit()
        self.example_edit.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.example_edit.setPlaceholderText("Paste the puzzle example here (saved to example.txt)")
        self.tabs.addTab(self.summary_view, "Summary")
        self.tabs.addTab(self.puzzle_view, "Puzzle")
        self.tabs.addTab(self._with_save(self.notes_edit, self.save_notes), "Notes")
        self.tabs.addTab(self._with_save(self.example_edit, self.save_example), "Example")
        v.addWidget(self.tabs, 1)

        split.addWidget(detail)
        split.setSizes([700, 700])

    def _with_save(self, editor: QPlainTextEdit, fn) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(editor)
        b = QPushButton("Save")
        b.clicked.connect(fn)
        lay.addWidget(b, 0, Qt.AlignmentFlag.AlignRight)
        return w

    # ------------------------------------------------------------ data

    def days(self) -> list[m.Day]:
        return [m.Day(self.year, n, self.cfg) for n in range(1, m.days_in_year(self.year) + 1)]

    def visible_days(self) -> list[m.Day]:
        """Unlocked (or already scaffolded) days, plus the next upcoming one with its countdown."""
        out = []
        for d in self.days():
            if d.unlocked or d.prepared:
                out.append(d)
            else:
                out.append(d)  # next day to come
                break
        return out

    def _default_row(self) -> int:
        """First unlocked day not prepared yet (where you'd continue), else the last unlocked one."""
        vis = self.visible_days()
        todo = [i for i, d in enumerate(vis) if d.unlocked and not d.prepared]
        unlocked = [i for i, d in enumerate(vis) if d.unlocked]
        return todo[0] if todo else (unlocked[-1] if unlocked else 0)

    def reload(self) -> None:
        self.cfg = m.Config.load()
        self.results = m.Results(self.cfg.results_path)
        self.setWindowTitle(f"Advent of Code {self.year}")
        self._fill_year_combo()
        langs = self.cfg.active_languages
        cols = self.BASE_COLS + [f"{l.name} P{p}" for l in langs for p in (1, 2)]
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._rebuild_run_buttons()
        self.refresh_table()
        self.load_detail()

    def refresh_table(self) -> None:
        langs = self.cfg.active_languages
        visible = self.visible_days()
        self.row_days = [d.num for d in visible]
        self.table.setRowCount(len(visible))  # grows by one row when a new day unlocks
        for r, day in enumerate(visible):
            puzzle = day.puzzle() if day.prepared else None
            answers = day.answers(puzzle) if day.prepared else {}
            cells = [
                (f"{day.num:>2}", None),
                (puzzle.title if puzzle else "", None),
                self._state_text(day),
                ("★" * len(answers), None),
            ]
            for lang in langs:
                for part in ("1", "2"):
                    status, value = m.part_status(day, lang, part, self.results, answers)
                    prefix, bg = STATUS_STYLE[status]
                    text = prefix + value if status in (m.CORRECT, m.WRONG, m.UNKNOWN) else prefix
                    cells.append((text, bg, status))
            for c, cell in enumerate(cells):
                text, bg = cell[0], cell[1]
                item = QTableWidgetItem(text)
                if bg is not None:
                    item.setBackground(bg)
                if len(cell) > 2:
                    item.setToolTip(cell[2])
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if c == 3:
                    item.setForeground(QColor("#c9a227"))
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if not day.unlocked and not day.prepared:
                    item.setForeground(QColor(128, 128, 128))
                self.table.setItem(r, c, item)

    def _state_text(self, day: m.Day) -> tuple[str, QColor | None]:
        if not day.unlocked:
            delta = day.unlock - datetime.now(timezone.utc)
            h, rem = divmod(int(delta.total_seconds()), 3600)
            when = f"in {h}h{rem // 60:02d}" if h < 24 else day.unlock.astimezone().strftime("%a %d %b %H:%M")
            return f"🔒 {when}" + (" (scaffolded)" if day.prepared else ""), None
        if not day.prepared:
            return "Ready to prepare", QColor(210, 153, 34, 110)
        if not day.input_path.exists():
            return "Prepared, no input", QColor(218, 54, 51, 110)
        return "Prepared", None

    # ------------------------------------------------------------ detail

    def _selection_changed(self) -> None:
        self.save_notes(quiet=True)
        rows = self.table.selectionModel().selectedRows()
        self.current = m.Day(self.year, self.row_days[rows[0].row()], self.cfg) if rows else None
        self.load_detail()

    def load_detail(self) -> None:
        day = self.current
        if day is None:
            return
        puzzle = day.puzzle()
        self.title_label.setText(f"Day {day.num}" + (f": {puzzle.title}" if puzzle else ""))

        unlock_local = day.unlock.astimezone().strftime("%a %d %b %Y %H:%M")
        files = []
        for lang in self.cfg.active_languages:
            files.append(f"{lang.name} {'✓' if day.source(lang).exists() else '—'}")
        bits = [
            f"Unlock{'ed' if day.unlocked else 's'} {unlock_local}",
            f"input.txt {'✓' if day.input_path.exists() else '—'}",
            (f"puzzle page fetched {puzzle.fetched_at:%d %b %H:%M} ({len(puzzle.parts_html)} part(s))"
             if puzzle else "puzzle page —"),
        ] + files
        self.info_label.setText(" · ".join(bits))

        # Prepare button explains exactly how many requests it may make.
        need_input = day.unlocked and not day.input_path.exists()
        need_puzzle = day.unlocked and not day.puzzle_path.exists()
        n_req = int(need_input) + int(need_puzzle)
        if not day.unlocked:
            self.prepare_btn.setText("Scaffold files (locked, no request)")
        elif n_req:
            self.prepare_btn.setText(f"Prepare day ({n_req} request{'s' if n_req > 1 else ''})")
        else:
            self.prepare_btn.setText("Generate missing files (no request)")
        self.refresh_btn.setEnabled(day.unlocked and day.puzzle_path.exists())

        answers = day.answers(puzzle) if day.prepared else {}
        manual = day.manual_answers() if day.prepared else {}
        site = puzzle.site_answers if puzzle else []
        for part, e in self.answer_edits.items():
            e.setText(manual.get(part, ""))
            i = int(part) - 1
            e.setPlaceholderText(f"from site: {site[i]}" if i < len(site) else "unknown")
            e.setEnabled(day.prepared)

        self.summary_view.setHtml(self._summary_html(day, puzzle, answers))
        self.puzzle_view.setHtml(
            "".join(puzzle.parts_html).replace('href="/', 'href="https://adventofcode.com/') if puzzle
            else "<p><i>Puzzle page not downloaded yet.</i></p>")

        self.notes_edit.setPlainText(day.notes_path.read_text(encoding="utf-8") if day.notes_path.exists() else "")
        self.notes_edit.document().setModified(False)
        self.notes_edit.setEnabled(day.prepared)
        ex = day.dir / "example.txt"
        self.example_edit.setPlainText(ex.read_text(encoding="utf-8") if ex.exists() else "")
        self.example_edit.setEnabled(day.prepared)
        for b in self.run_buttons:
            b.setEnabled(day.prepared)

    def _summary_html(self, day: m.Day, puzzle: m.Puzzle | None, answers: dict) -> str:
        if not puzzle:
            return ("<p><i>No puzzle page cached for this day.</i></p>"
                    "<p>Use <b>Prepare day</b>: cmake downloads the input and the puzzle page once.</p>")
        out = [f"<h2>Day {day.num}: {esc(puzzle.title)}</h2>"]
        for i, q in enumerate(puzzle.summary(), start=1):
            ans = answers.get(str(i))
            out.append(f"<h3>Part {i}</h3><p>{esc(q)}</p>")
            out.append(f"<p>Answer: <code>{esc(ans)}</code> ★</p>" if ans else "<p>Not solved yet.</p>")
            for lang in self.cfg.active_languages:
                status, value = m.part_status(day, lang, str(i), self.results, answers)
                res = self.results.get(day.key, lang.id).get("parts", {}).get(str(i))
                timing = f" in {res['ms']:.3f} ms" if res else ""
                out.append(f"<p>&nbsp;&nbsp;{esc(lang.name)}: {status} {esc(value)}{timing}</p>")
        if len(puzzle.parts_html) == 1:
            out.append("<p><i>Part 2 text appears after solving part 1: use "
                       "<b>Refresh puzzle text</b> (1 request) when you get there.</i></p>")
        if day.notes_path.exists():
            out.append("<h3>Notes</h3><pre>" + esc(day.notes_path.read_text(encoding="utf-8")) + "</pre>")
        return "".join(out)

    def _rebuild_run_buttons(self) -> None:
        while self.run_row.count():
            w = self.run_row.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.run_buttons = []
        for lang in self.cfg.active_languages:
            b = QPushButton(f"Run {lang.name}")
            b.clicked.connect(lambda _=False, l=lang: self.run_day(self.current, [l], self.example_cb.isChecked()))
            self.run_buttons.append(b)
        b = QPushButton("Run all languages")
        b.clicked.connect(lambda: self.run_day(self.current, self.cfg.active_languages, self.example_cb.isChecked()))
        self.run_buttons.append(b)
        self.example_cb = QCheckBox("on example.txt")
        for w in self.run_buttons + [self.example_cb]:
            self.run_row.addWidget(w)
        self.run_row.addStretch()

    # ------------------------------------------------------------ actions

    def _log(self, text: str) -> None:
        self.log.moveCursor(QTextCursor.MoveOperation.End)
        self.log.insertPlainText(text)
        self.log.ensureCursorVisible()

    def _busy(self, busy: bool) -> None:
        self.busy_label.setText("  ⏳ running…" if busy else "")
        self.prepare_btn.setEnabled(not busy)

    def _cmake(self, title: str, args: list[str], on_done=None) -> None:
        self.queue.add(m_step(title, ["cmake", *args], on_done))

    def configure(self) -> None:
        self._cmake("Configure", ["--preset", self.cfg.cmake_preset], lambda *_: self.reload())

    def _ensure_configured(self) -> None:
        if not (self.cfg.build_path / "CMakeCache.txt").exists():
            self.configure()

    def build_all(self) -> None:
        self._ensure_configured()
        self._cmake("Build all", ["--build", str(self.cfg.build_path)])

    def prepare_day(self) -> None:
        day = self.current
        if day is None or self.queue.proc is not None:
            return
        self._cmake(f"Prepare {day.year} day {day.num}",
                    ["--preset", self.cfg.cmake_preset, f"-DYEAR={day.year}", f"-DDAY={day.num}"],
                    lambda *_: self.reload())

    def refresh_puzzle(self) -> None:
        day = self.current
        if day is None or not day.puzzle_path.exists():
            return
        age = datetime.now().timestamp() - day.puzzle_path.stat().st_mtime
        if age < MIN_REFRESH_INTERVAL_S:
            QMessageBox.information(self, "Refresh puzzle", "The puzzle page was fetched less than a minute ago.")
            return
        if QMessageBox.question(
                self, "Refresh puzzle",
                f"Re-download the day {day.num} puzzle page?\nThis makes exactly 1 request to adventofcode.com "
                "(the input is not re-downloaded).") != QMessageBox.StandardButton.Yes:
            return
        self._cmake(f"Refresh puzzle {day.year} day {day.num}",
                    ["--preset", self.cfg.cmake_preset, f"-DYEAR={day.year}", f"-DDAY={day.num}",
                     "-DAOC_REFRESH_PUZZLE=ON"],
                    lambda *_: self.reload())

    def run_day(self, day: m.Day | None, langs: list[m.Language], example: bool = False) -> None:
        if day is None or not day.prepared:
            return
        input_file = day.dir / "example.txt" if example else day.input_path
        if any(l.build for l in langs):
            self._ensure_configured()
        for lang in langs:
            if not day.source(lang).exists():
                self._log(f"\n{day.name}: no {lang.name} source, skipped\n")
                continue

            def on_run(code, out, lang=lang):
                if not example:  # only real-input runs count for the status
                    self.results.set(day.key, lang.id, m.parse_output(out), code == 0)
                    self.refresh_table()
                    if self.current and self.current.key == day.key:
                        self.load_detail()

            run = m_step(f"{day.key} {lang.name}{' (example)' if example else ''}",
                         day.command(lang, "run", input_file), on_run, cwd=day.dir)
            if lang.build:
                def on_build(code, _out, run=run, lang=lang):
                    if code == 0:
                        self.queue.add(run, front=True)
                    elif not example:
                        self.results.set(day.key, lang.id, {}, False)
                        self.refresh_table()
                self.queue.add(m_step(f"Build {day.key} {lang.name}", day.command(lang, "build"), on_build))
            else:
                self.queue.add(run)

    def run_all(self) -> None:
        for day in self.days():
            if day.prepared and day.input_path.exists():
                self.run_day(day, self.cfg.active_languages)

    def save_answers(self) -> None:
        if self.current and self.current.prepared:
            self.current.save_manual_answers({p: e.text().strip() for p, e in self.answer_edits.items()})
            self.refresh_table()
            self.load_detail()

    def save_notes(self, quiet: bool = False) -> None:
        day = self.current
        if day is None or not day.prepared:
            return
        if quiet and not self.notes_edit.document().isModified():
            return
        text = self.notes_edit.toPlainText()
        if text.strip() or day.notes_path.exists():
            day.notes_path.write_text(text, encoding="utf-8")
        self.notes_edit.document().setModified(False)
        if not quiet:
            self.load_detail()

    def save_example(self) -> None:
        if self.current and self.current.prepared:
            (self.current.dir / "example.txt").write_text(self.example_edit.toPlainText(), encoding="utf-8")
            self._log(f"\nSaved {self.current.name}/example.txt\n")

    def open_folder(self) -> None:
        if self.current and self.current.prepared:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.current.dir)))

    def open_vscode(self) -> None:
        code = shutil.which("code")
        if not code:
            QMessageBox.warning(self, "VS Code", "`code` not found in PATH.")
            return
        args = [str(m.ROOT)]
        if self.current and self.current.prepared:
            args += [str(self.current.source(l)) for l in self.cfg.active_languages
                     if self.current.source(l).exists()]
        subprocess.Popen([code, *args], cwd=m.ROOT, creationflags=NO_WINDOW)

    def edit_languages(self) -> None:
        if LanguagesDialog(m.Config.load(), self).exec():
            self.reload()
            self._log("\nLanguages saved to aoc.json. Use Prepare on a day to generate missing sources.\n")

    def closeEvent(self, e) -> None:
        self.save_notes(quiet=True)
        super().closeEvent(e)


def m_step(title: str, cmd: list[str], on_done=None, cwd: Path = m.ROOT) -> Step:
    return Step(title, cmd, cwd, on_done)


def _show_exception(exc_type, exc, tb) -> None:
    """Under pythonw there is no console: surface errors instead of losing them."""
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    if sys.stderr:
        sys.stderr.write(text)
    QMessageBox.critical(None, "Dashboard error", text)


def main() -> None:
    if sys.platform == "win32":  # own taskbar entry instead of grouping under python
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("aoc.dashboard")
    app = QApplication(sys.argv)
    sys.excepthook = _show_exception
    app.setStyle("Fusion")
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
