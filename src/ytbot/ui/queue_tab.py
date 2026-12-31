from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ytbot.queue_worker import get_worker
from ytbot.schema import parse_scenes_json, scenes_to_json
from ytbot.settings import load_settings
from ytbot.store import clear_queued_jobs, enqueue_job, list_jobs
from ytbot.voices import default_voice, voices_for


class QueueTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.title = QLineEdit()
        self.mode = QComboBox()
        self.mode.addItems(["shorts", "long"])
        self.language = QComboBox()
        self.language.addItems(["en", "hi"])
        self.language.currentTextChanged.connect(self._refresh_voices)
        self.voice = QComboBox()
        self.description = QPlainTextEdit()
        self.description.setMaximumHeight(70)
        self.tags = QLineEdit()
        self.tags.setPlaceholderText("comma-separated tags")
        form.addRow("Title", self.title)
        form.addRow("Mode", self.mode)
        form.addRow("Language", self.language)
        form.addRow("Voice", self.voice)
        form.addRow("Description", self.description)
        form.addRow("Tags", self.tags)
        layout.addLayout(form)

        layout.addWidget(QLabel("Scenes JSON (scenes only)"))
        self.scenes = QPlainTextEdit()
        self.scenes.setPlaceholderText(
            '{\n  "scenes": [\n    {"image": "...", "narration": "..."}\n  ]\n}'
        )
        layout.addWidget(self.scenes)

        row = QHBoxLayout()
        open_btn = QPushButton("Open JSON file")
        queue_btn = QPushButton("Add to queue")
        clear_btn = QPushButton("Clear queued")
        open_btn.clicked.connect(self.open_file)
        queue_btn.clicked.connect(self.add_job)
        clear_btn.clicked.connect(self.clear_queued)
        row.addWidget(open_btn)
        row.addWidget(queue_btn)
        row.addWidget(clear_btn)
        layout.addLayout(row)

        self.status = QLabel("")
        layout.addWidget(self.status)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["id", "title", "mode", "lang", "status", "error"])
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)

        self._refresh_voices(self.language.currentText())
        self.reload()

    def _refresh_voices(self, lang: str) -> None:
        self.voice.clear()
        s = load_settings()
        preferred = s.default_voice_en if lang == "en" else s.default_voice_hi
        for code, label in voices_for(lang):
            self.voice.addItem(f"{label} — {code}", code)
        idx = self.voice.findData(preferred)
        if idx < 0:
            idx = self.voice.findData(default_voice(lang))
        if idx >= 0:
            self.voice.setCurrentIndex(idx)

    def open_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Scenes JSON", "", "JSON (*.json)")
        if not path:
            return
        self.scenes.setPlainText(Path(path).read_text(encoding="utf-8"))

    def add_job(self) -> None:
        title = self.title.text().strip()
        if not title:
            QMessageBox.warning(self, "Queue", "Title is required.")
            return
        raw = self.scenes.toPlainText()
        try:
            scenes = parse_scenes_json(raw)
            scenes_json = scenes_to_json(scenes)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid scenes JSON", str(exc))
            return
        tags = [t.strip() for t in self.tags.text().split(",") if t.strip()]
        voice = self.voice.currentData() or default_voice(self.language.currentText())
        jid = enqueue_job(
            title=title,
            mode=self.mode.currentText(),
            language=self.language.currentText(),
            voice=voice,
            description=self.description.toPlainText().strip(),
            tags=tags,
            scenes_json=scenes_json,
        )
        self.status.setText(f"Queued job #{jid}")
        get_worker().kick()
        self.reload()

    def clear_queued(self) -> None:
        n = QMessageBox.question(
            self,
            "Clear queued",
            "Remove all jobs with status queued?",
        )
        if n != QMessageBox.StandardButton.Yes:
            return
        removed = clear_queued_jobs()
        self.status.setText(f"Cleared {removed} queued job(s).")
        self.reload()

    def reload(self) -> None:
        rows = list_jobs(100)
        self.table.setRowCount(len(rows))
        for i, j in enumerate(rows):
            vals = [
                j["id"],
                j["title"],
                j["mode"],
                j["language"],
                j["status"],
                (j.get("error") or "")[:120],
            ]
            for c, v in enumerate(vals):
                self.table.setItem(i, c, QTableWidgetItem(str(v)))
