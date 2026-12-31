from __future__ import annotations

from PyQt6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ytbot.settings import SD_MODELS, load_settings, save_settings
from ytbot.voices import voices_for


class SettingsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        s = load_settings()
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.sd_model = QComboBox()
        for mid, label in SD_MODELS:
            self.sd_model.addItem(label, mid)
        idx = self.sd_model.findData(s.sd_model)
        if idx >= 0:
            self.sd_model.setCurrentIndex(idx)

        self.encoder = QLineEdit(s.ffmpeg_encoder)
        self.privacy = QComboBox()
        self.privacy.addItems(["unlisted", "private", "public"])
        self.privacy.setCurrentText(s.default_privacy)

        self.voice_en = QComboBox()
        for code, label in voices_for("en"):
            self.voice_en.addItem(f"{label} — {code}", code)
        idx = self.voice_en.findData(s.default_voice_en)
        if idx >= 0:
            self.voice_en.setCurrentIndex(idx)

        self.voice_hi = QComboBox()
        for code, label in voices_for("hi"):
            self.voice_hi.addItem(f"{label} — {code}", code)
        idx = self.voice_hi.findData(s.default_voice_hi)
        if idx >= 0:
            self.voice_hi.setCurrentIndex(idx)

        form.addRow("SD model", self.sd_model)
        form.addRow("FFmpeg encoder", self.encoder)
        form.addRow("Default upload privacy", self.privacy)
        form.addRow("Default EN voice", self.voice_en)
        form.addRow("Default HI voice", self.voice_hi)
        layout.addLayout(form)

        save = QPushButton("Save settings")
        save.clicked.connect(self.save)
        layout.addWidget(save)
        layout.addWidget(
            QLabel(
                "DreamShaper 8 is the quality default for an 8GB RTX 5070. "
                "SD-Turbo is faster. Models download from Hugging Face on first use."
            )
        )
        layout.addStretch()

    def save(self) -> None:
        s = load_settings()
        s.sd_model = self.sd_model.currentData() or "Lykon/dreamshaper-8"
        s.ffmpeg_encoder = self.encoder.text().strip() or "h264_nvenc"
        s.default_privacy = self.privacy.currentText()
        s.default_voice_en = self.voice_en.currentData() or "en-US-AndrewNeural"
        s.default_voice_hi = self.voice_hi.currentData() or "hi-IN-MadhurNeural"
        if "turbo" in s.sd_model.lower():
            s.sd_steps = 4
            s.sd_guidance = 0.0
        else:
            s.sd_steps = 20
            s.sd_guidance = 7.0
        save_settings(s)
        QMessageBox.information(self, "Settings", "Saved.")
