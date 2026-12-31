from __future__ import annotations

import os
import sys

# Prefer Windows Media Foundation for local H.264/AAC MP4 playback.
os.environ.setdefault("QT_MEDIA_BACKEND", "windows")

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QAction, QColor, QIcon, QPixmap
from PyQt6.QtWidgets import QApplication, QMainWindow, QMenu, QSystemTrayIcon, QTabWidget

from ytbot.logutil import setup_logging
from ytbot.paths import ensure_dirs
from ytbot.queue_worker import get_worker
from ytbot.store import init_db, stats
from ytbot.ui.channels_tab import ChannelsTab
from ytbot.ui.dashboard import DashboardTab
from ytbot.ui.library import LibraryTab
from ytbot.ui.queue_tab import QueueTab
from ytbot.ui.settings_tab import SettingsTab

STYLES = """
QMainWindow, QWidget { background: #121212; color: #eee; font-size: 14px; }
QTabWidget::pane { border: 1px solid #333; }
QTabBar::tab { background: #1e1e1e; padding: 10px 16px; }
QTabBar::tab:selected { background: #2d2d2d; }
QPushButton { background: #cc0000; color: white; border: none; padding: 8px 14px; border-radius: 4px; }
QPushButton:hover { background: #e10600; }
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QTableWidget, QListWidget {
  background: #1b1b1b; color: #eee; border: 1px solid #333; padding: 6px;
}
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("JSON Video Studio")
        self.resize(1200, 780)
        tabs = QTabWidget()
        self.queue = QueueTab()
        self.dashboard = DashboardTab()
        self.channels = ChannelsTab()
        self.library = LibraryTab()
        tabs.addTab(self.queue, "Queue")
        tabs.addTab(self.dashboard, "Dashboard")
        tabs.addTab(self.channels, "Channels")
        tabs.addTab(SettingsTab(), "Settings")
        tabs.addTab(self.library, "Library")
        tabs.currentChanged.connect(self._on_tab)
        self.setCentralWidget(tabs)
        self._tabs = tabs
        self._setup_tray()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_status)
        self._timer.start(3000)
        self._refresh_status()

    def _on_tab(self, idx: int) -> None:
        if idx == 0:
            self.queue.reload()
        elif idx == 1:
            self.dashboard.reload()
        elif idx == 2:
            self.channels.reload()
        elif idx == 4:
            self.library.reload()

    def _refresh_status(self) -> None:
        s = stats()
        busy = get_worker().busy
        self.setWindowTitle(
            f"JSON Video Studio — queued={s['queued']} running={s['running']} "
            f"videos={s['videos']} {'[RENDERING]' if busy else ''}"
        )
        # soft-refresh open tabs when worker finishes
        if self._tabs.currentIndex() == 0:
            self.queue.reload()
        elif self._tabs.currentIndex() == 1:
            self.dashboard.reload()

    def _setup_tray(self) -> None:
        pix = QPixmap(64, 64)
        pix.fill(QColor("#cc0000"))
        self.tray = QSystemTrayIcon(QIcon(pix), self)
        self.tray.setToolTip("JSON Video Studio")
        menu = QMenu()
        show = QAction("Show", self)
        quit_a = QAction("Quit", self)
        show.triggered.connect(self.showNormal)
        quit_a.triggered.connect(QApplication.instance().quit)
        menu.addAction(show)
        menu.addAction(quit_a)
        self.tray.setContextMenu(menu)
        self.tray.show()

    def closeEvent(self, event) -> None:  # noqa: N802
        event.ignore()
        self.hide()
        self.tray.showMessage("JSON Video Studio", "Still running in the tray (queue worker active).")


def run_app() -> int:
    ensure_dirs()
    init_db()
    setup_logging()
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLES)
    app.setQuitOnLastWindowClosed(False)
    win = MainWindow()

    def on_change() -> None:
        # called from worker thread — bounce to UI via timer already polling
        pass

    worker = get_worker(on_change=on_change)
    worker.start()
    win.show()
    code = app.exec()
    worker.stop()
    return code
