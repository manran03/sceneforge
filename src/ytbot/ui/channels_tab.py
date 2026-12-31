from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ytbot.paths import SECRETS
from ytbot.store import add_channel, delete_channel, list_channels
from ytbot.youtube_api import oauth_status, sign_in


class ChannelsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        self.name = QLineEdit()
        self.name.setPlaceholderText("Channel display name")
        add_btn = QPushButton("Add channel")
        add_btn.clicked.connect(self.add)
        row.addWidget(self.name, 2)
        row.addWidget(add_btn)
        layout.addLayout(row)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["id", "name", "oauth", "actions"])
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)
        self.hint = QLabel(
            "Add a channel, import its Google OAuth client_secret JSON, then Sign in. "
            "Each channel has its own token."
        )
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.reload()

    def add(self) -> None:
        name = self.name.text().strip()
        if not name:
            return
        # provisional files; rewritten after we know the id
        try:
            cid = add_channel(name, "pending.json", "pending.json")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Add channel", str(exc))
            return
        secret = f"client_secret_channel_{cid}.json"
        token = f"token_channel_{cid}.json"
        from ytbot.store import connect

        with connect() as conn:
            conn.execute(
                "UPDATE channels SET client_secret_file=?, token_file=? WHERE id=?",
                (secret, token, cid),
            )
        self.name.clear()
        self.reload()

    def reload(self) -> None:
        rows = list_channels()
        self.table.setRowCount(len(rows))
        for i, ch in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(str(ch["id"])))
            self.table.setItem(i, 1, QTableWidgetItem(ch["name"]))
            self.table.setItem(i, 2, QTableWidgetItem(oauth_status(ch["token_file"])))
            cell = QWidget()
            hl = QHBoxLayout(cell)
            hl.setContentsMargins(0, 0, 0, 0)
            imp = QPushButton("Import secret")
            sign = QPushButton("Sign in")
            rem = QPushButton("Remove")
            cid = ch["id"]
            imp.clicked.connect(lambda _=False, c=cid: self.import_secret(c))
            sign.clicked.connect(lambda _=False, c=cid: self.signin(c))
            rem.clicked.connect(lambda _=False, c=cid: self.remove(c))
            hl.addWidget(imp)
            hl.addWidget(sign)
            hl.addWidget(rem)
            self.table.setCellWidget(i, 3, cell)

    def import_secret(self, channel_id: int) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "OAuth client JSON", "", "JSON (*.json)")
        if not path:
            return
        from ytbot.store import get_channel

        ch = get_channel(channel_id)
        if not ch:
            return
        SECRETS.mkdir(parents=True, exist_ok=True)
        dest = SECRETS / ch["client_secret_file"]
        dest.write_bytes(Path(path).read_bytes())
        QMessageBox.information(self, "OAuth", f"Saved to {dest}")
        self.reload()

    def signin(self, channel_id: int) -> None:
        from ytbot.store import get_channel

        ch = get_channel(channel_id)
        if not ch:
            return
        try:
            sign_in(ch["client_secret_file"], ch["token_file"])
            QMessageBox.information(self, "OAuth", f"Signed in: {ch['name']}")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "OAuth failed", str(exc))
        self.reload()

    def remove(self, channel_id: int) -> None:
        n = QMessageBox.question(self, "Remove", "Remove this channel record?")
        if n != QMessageBox.StandardButton.Yes:
            return
        delete_channel(channel_id)
        self.reload()
