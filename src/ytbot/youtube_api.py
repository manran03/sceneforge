from __future__ import annotations

from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from ytbot.paths import SECRETS

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
]


def secret_path(filename: str) -> Path:
    return SECRETS / Path(filename).name


def token_path_for(channel_id: int) -> Path:
    return SECRETS / f"token_channel_{channel_id}.json"


def oauth_status(token_file: str) -> str:
    tp = secret_path(token_file)
    if not tp.exists():
        return "not signed in"
    try:
        creds = Credentials.from_authorized_user_file(str(tp), SCOPES)
        if creds.valid:
            return "valid"
        if creds.refresh_token:
            return "refresh available"
        return "expired"
    except Exception as exc:  # noqa: BLE001
        return f"error: {exc}"


def load_creds(client_secret_file: str, token_file: str) -> Credentials:
    SECRETS.mkdir(parents=True, exist_ok=True)
    tp = secret_path(token_file)
    creds = None
    if tp.exists():
        creds = Credentials.from_authorized_user_file(str(tp), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        tp.write_text(creds.to_json(), encoding="utf-8")
    if not creds or not creds.valid:
        secret = secret_path(client_secret_file)
        if not secret.exists():
            raise FileNotFoundError(f"Missing OAuth client file: {secret}")
        flow = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES)
        creds = flow.run_local_server(port=0)
        tp.write_text(creds.to_json(), encoding="utf-8")
    return creds


def sign_in(client_secret_file: str, token_file: str) -> None:
    load_creds(client_secret_file, token_file)


def upload_video(
    *,
    client_secret_file: str,
    token_file: str,
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    mode: str,
    privacy: str = "unlisted",
) -> str:
    creds = load_creds(client_secret_file, token_file)
    yt = build("youtube", "v3", credentials=creds)
    desc = description or ""
    tag_list = list(tags)
    if mode == "shorts" and "#Shorts" not in desc and "#shorts" not in desc.lower():
        desc = (desc + "\n\n#Shorts").strip()
        if "Shorts" not in tag_list:
            tag_list.append("Shorts")
    body = {
        "snippet": {
            "title": title[:100],
            "description": desc[:5000],
            "tags": tag_list[:15],
            "categoryId": "22",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(
        str(video_path),
        chunksize=8 * 1024 * 1024,
        resumable=True,
        mimetype="video/mp4",
    )
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _status, response = req.next_chunk()
    return response["id"]
