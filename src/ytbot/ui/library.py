from __future__ import annotations

from PyQt6.QtWidgets import QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from ytbot.store import library_rows


class LibraryTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        btn = QPushButton("Refresh")
        btn.clicked.connect(self.reload)
        layout.addWidget(btn)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        layout.addWidget(self.view)
        self.reload()

    def reload(self) -> None:
        lines = []
        for v in library_rows(100):
            ups = v.get("uploads") or []
            if ups:
                chans = ", ".join(
                    f"{u['channel_name']}={u.get('youtube_id') or u['status']}" for u in ups
                )
            else:
                chans = "(not uploaded)"
            lines.append(
                f"#{v['id']} [{v['mode']}/{v['language']}] {v['title']}\n"
                f"  file: {v['video_path']}\n"
                f"  channels: {chans}\n"
            )
        self.view.setPlainText("\n".join(lines) if lines else "(empty)")
