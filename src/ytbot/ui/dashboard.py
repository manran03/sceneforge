from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from PyQt6.QtCore import Qt, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ytbot.settings import load_settings
from ytbot.store import add_upload, get_channel, get_video, list_channels, list_videos, uploads_for_video
from ytbot.youtube_api import upload_video


class UploadWorker(QThread):
    finished_ok = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, video: dict, channel_ids: list[int]):
        super().__init__()
        self.video = video
        self.channel_ids = channel_ids

    def run(self) -> None:
        settings = load_settings()
        tags = json.loads(self.video.get("tags") or "[]")
        results = []
        for cid in self.channel_ids:
            ch = get_channel(cid)
            if not ch:
                self.failed.emit(f"channel {cid} missing")
                return
            try:
                yt_id = upload_video(
                    client_secret_file=ch["client_secret_file"],
                    token_file=ch["token_file"],
                    video_path=Path(self.video["video_path"]),
                    title=self.video["title"],
                    description=self.video.get("description") or "",
                    tags=tags,
                    mode=self.video["mode"],
                    privacy=settings.default_privacy,
                )
                add_upload(self.video["id"], cid, yt_id, "uploaded")
                results.append(f"{ch['name']}: {yt_id}")
            except Exception as exc:  # noqa: BLE001
                add_upload(self.video["id"], cid, None, "failed", str(exc))
                self.failed.emit(f"{ch['name']}: {exc}")
                return
        self.finished_ok.emit("; ".join(results))


class DashboardTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)

        left = QVBoxLayout()
        left.addWidget(QLabel("Rendered videos"))
        self.list = QListWidget()
        self.list.currentItemChanged.connect(self.show_item)
        left.addWidget(self.list)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.reload)
        left.addWidget(refresh)
        layout.addLayout(left, 1)

        right = QVBoxLayout()

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(1.0)
        self.player.setAudioOutput(self.audio)
        self.video_widget = QVideoWidget()
        self.video_widget.setMinimumHeight(360)
        self.player.setVideoOutput(self.video_widget)
        self.player.errorOccurred.connect(self._on_player_error)
        self.player.mediaStatusChanged.connect(self._on_media_status)
        right.addWidget(self.video_widget)

        controls = QHBoxLayout()
        self.play_btn = QPushButton("Play")
        self.pause_btn = QPushButton("Pause")
        self.stop_btn = QPushButton("Stop")
        self.ext_btn = QPushButton("Open in Windows player")
        self.open_btn = QPushButton("Open folder")
        self.play_btn.clicked.connect(self.play)
        self.pause_btn.clicked.connect(self.player.pause)
        self.stop_btn.clicked.connect(self.player.stop)
        self.ext_btn.clicked.connect(self.open_external)
        self.open_btn.clicked.connect(self.open_folder)
        controls.addWidget(self.play_btn)
        controls.addWidget(self.pause_btn)
        controls.addWidget(self.stop_btn)
        controls.addWidget(self.ext_btn)
        controls.addWidget(self.open_btn)
        right.addLayout(controls)

        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        self.seek.sliderMoved.connect(self.player.setPosition)
        self.player.positionChanged.connect(self._on_position)
        self.player.durationChanged.connect(self._on_duration)
        right.addWidget(self.seek)

        self.player_status = QLabel("")
        self.player_status.setStyleSheet("color: #f88;")
        right.addWidget(self.player_status)

        self.meta = QLabel("Select a video")
        self.meta.setWordWrap(True)
        self.scenes = QPlainTextEdit()
        self.scenes.setReadOnly(True)
        right.addWidget(self.meta)
        right.addWidget(QLabel("Scenes JSON"))
        right.addWidget(self.scenes)

        right.addWidget(QLabel("Upload to channels (multi-select)"))
        self.channels = QListWidget()
        self.channels.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        right.addWidget(self.channels)
        self.upload_btn = QPushButton("Upload selected channels")
        self.upload_btn.clicked.connect(self.upload)
        right.addWidget(self.upload_btn)
        self.upload_status = QLabel("")
        right.addWidget(self.upload_status)
        right.addWidget(QLabel("Upload history for this video"))
        self.history = QPlainTextEdit()
        self.history.setReadOnly(True)
        self.history.setMaximumHeight(100)
        right.addWidget(self.history)
        layout.addLayout(right, 2)

        self._current: dict | None = None
        self._worker: UploadWorker | None = None
        self.reload()

    def _video_path(self) -> Path | None:
        if not self._current:
            return None
        path = Path(self._current.get("video_path") or "")
        return path if path.exists() else None

    def play(self) -> None:
        path = self._video_path()
        if not path:
            self.player_status.setText("Video file missing on disk.")
            return
        self.player_status.setText("")
        # Re-set source each play — Qt WMF is flaky if source was set while widget hidden.
        url = QUrl.fromLocalFile(str(path.resolve()))
        if self.player.source() != url:
            self.player.setSource(url)
        self.audio.setVolume(1.0)
        self.player.play()
        QTimer.singleShot(800, self._check_playing)

    def _check_playing(self) -> None:
        state = self.player.playbackState()
        if state != QMediaPlayer.PlaybackState.PlayingState:
            err = self.player.errorString() or "in-app player did not start"
            self.player_status.setText(f"{err} — use “Open in Windows player”.")

    def _on_player_error(self, *_args) -> None:
        msg = self.player.errorString() or "playback error"
        self.player_status.setText(msg)

    def _on_media_status(self, status) -> None:
        if status == QMediaPlayer.MediaStatus.InvalidMedia:
            self.player_status.setText("Invalid media for in-app player — use Windows player.")

    def open_external(self) -> None:
        path = self._video_path()
        if not path:
            QMessageBox.warning(self, "Open", "Video file missing on disk.")
            return
        os.startfile(str(path.resolve()))  # noqa: S606 — open local file with default app

    def _on_position(self, pos: int) -> None:
        if not self.seek.isSliderDown():
            self.seek.setValue(pos)

    def _on_duration(self, dur: int) -> None:
        self.seek.setRange(0, max(dur, 0))

    def open_folder(self) -> None:
        path = self._video_path()
        if not path:
            QMessageBox.warning(self, "Open", "Video file missing on disk.")
            return
        subprocess.run(["explorer", "/select,", str(path)], check=False)

    def reload(self) -> None:
        current_id = self._current["id"] if self._current else None
        self.list.clear()
        for v in list_videos(100):
            item = QListWidgetItem(
                f"#{v['id']} {v['title']} ({v['mode']}/{v['language']}) {v.get('duration_s') or 0:.0f}s"
            )
            item.setData(Qt.ItemDataRole.UserRole, v)
            self.list.addItem(item)
            if current_id and v["id"] == current_id:
                self.list.setCurrentItem(item)
        self._reload_channels()

    def _reload_channels(self) -> None:
        self.channels.clear()
        for ch in list_channels():
            item = QListWidgetItem(ch["name"])
            item.setData(Qt.ItemDataRole.UserRole, ch["id"])
            self.channels.addItem(item)

    def show_item(self, item: QListWidgetItem | None) -> None:
        if not item:
            return
        v = item.data(Qt.ItemDataRole.UserRole)
        self._current = v
        self.meta.setText(
            f"{v['title']}\nmode={v['mode']} language={v['language']} voice={v['voice']}\n"
            f"duration={v.get('duration_s') or 0:.1f}s\n{v['video_path']}"
        )
        self.scenes.setPlainText(v.get("scenes_json") or "")
        self.player_status.setText("")

        self.player.stop()
        path = Path(v.get("video_path") or "")
        if path.exists():
            self.player.setSource(QUrl.fromLocalFile(str(path.resolve())))
        else:
            self.player.setSource(QUrl())
            self.player_status.setText("Video file missing on disk.")

        hist = uploads_for_video(v["id"])
        if hist:
            lines = [
                f"{u['channel_name']}: {u['status']} yt={u.get('youtube_id') or '-'} {u.get('error') or ''}"
                for u in hist
            ]
            self.history.setPlainText("\n".join(lines))
        else:
            self.history.setPlainText("(no uploads yet)")

    def upload(self) -> None:
        if not self._current:
            QMessageBox.information(self, "Upload", "Select a rendered video first.")
            return
        ids = [i.data(Qt.ItemDataRole.UserRole) for i in self.channels.selectedItems()]
        if not ids:
            QMessageBox.information(self, "Upload", "Select at least one channel.")
            return
        video = get_video(self._current["id"])
        if not video:
            return
        if not Path(video["video_path"]).exists():
            QMessageBox.warning(self, "Upload", "Video file missing on disk.")
            return
        self.upload_btn.setEnabled(False)
        self.upload_status.setText("Uploading…")
        self._worker = UploadWorker(video, ids)
        self._worker.finished_ok.connect(self._upload_done)
        self._worker.failed.connect(self._upload_fail)
        self._worker.start()

    def _upload_done(self, msg: str) -> None:
        self.upload_btn.setEnabled(True)
        self.upload_status.setText(f"Uploaded: {msg}")
        if self._current:
            self.show_item(self.list.currentItem())

    def _upload_fail(self, err: str) -> None:
        self.upload_btn.setEnabled(True)
        self.upload_status.setText(f"Failed: {err}")
        if self._current:
            self.show_item(self.list.currentItem())
