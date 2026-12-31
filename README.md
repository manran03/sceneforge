# SceneForge

**Turn a list of scenes into a finished, narrated video, then publish it to YouTube, all from one Windows desktop app.**

You write the scenes as JSON: an image prompt and a line of narration for each. SceneForge generates the pictures with Stable Diffusion on your own GPU, voices the narration, animates and stitches everything into an MP4, and uploads it to the channels you pick once you have watched it.

<p align="center">
  <img src="docs/images/demo.gif" width="270" alt="A vertical Short about black holes made with SceneForge">
  <br><em>A 31-second Short made with the app (sped up 4x, silent preview)</em>
</p>

> The app window is titled **JSON Video Studio**, and the Python package is `ytbot`. Both are this project.

## Features

- **Scenes in, video out.** The only script format is a short JSON file.
- **Shorts and long videos.** 1080x1920 or 1920x1080, at 30 fps.
- **English and Hindi**, with six neural voices.
- **Images made locally** with Stable Diffusion. Choose between three models.
- **Narration sets the timing.** Each picture stays on screen exactly as long as its line takes to say.
- **Movement and fades.** Slow zooms and pans alternate between scenes.
- **A queue that runs one job at a time**, so jobs never compete for GPU memory. It keeps working from the system tray when you close the window.
- **You approve every upload.** Nothing goes to YouTube until you press the upload button.
- **Multiple YouTube channels**, each with its own sign-in. Send one video to several at once.

## How it works

```mermaid
flowchart LR
    A[Scenes JSON] --> B[Queue]
    B --> C[Voice each scene<br>edge-tts]
    C --> D[Generate images<br>Stable Diffusion]
    D --> E[Animate and join<br>MoviePy + FFmpeg]
    E --> F[Watch it in<br>the Dashboard]
    F -->|you press upload| G[YouTube channels]
```

If a job fails, its error and scenes are saved in `failed/job_<id>/` and the queue moves on to the next one.

## Requirements

| | |
| --- | --- |
| System | Windows 10 or 11 |
| Python | 3.10 or newer |
| GPU | NVIDIA recommended. The default model suits an 8 GB card. It falls back to the CPU, which is very slow |
| FFmpeg | `ffmpeg` and `ffprobe` on your PATH |
| Internet | For voices (edge-tts is an online service), the first model download, and uploads |

## Install

```powershell
git clone https://github.com/manran03/shortTubes.git sceneforge
cd sceneforge
python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
pip install -r requirements-sd.txt
```

The CUDA build of PyTorch depends on your card and driver. If `cu128` doesn't suit yours, pick another at [pytorch.org](https://pytorch.org).

## Make your first video

Start the app:

```powershell
python app.py
```

1. On the **Queue** tab, enter a title and choose the mode, language and voice.
2. Paste your scenes, or press **Open JSON file** and choose [`examples/sample_scenes.json`](examples/sample_scenes.json).
3. Press **Add to queue**. The first run also downloads the image model.
4. When the job says `done`, open **Dashboard** to watch it. The MP4 is in `output/`.

![Queue tab with a title, voice and scenes filled in](docs/images/queue.png)

### Scenes format

```json
{
  "scenes": [
    {
      "image": "cinematic deep space nebula, purple and blue, no text, photoreal",
      "narration": "Black holes look eternal. They are not."
    },
    {
      "image": "glowing event horizon with faint Hawking radiation particles, no text",
      "narration": "Hawking radiation lets them slowly evaporate over unimaginable time."
    }
  ]
}
```

Every scene needs both fields. A plain array of scenes works too. Title, description and tags go in the form, not in the JSON.

The total narration has to fit the mode, or the job fails:

| Mode | Size | Narration length |
| --- | --- | --- |
| `shorts` | 1080x1920 | 8 to 62 seconds |
| `long` | 1920x1080 | 1 to 30 minutes |

## Review and upload

The Dashboard plays the video, shows its scenes, and keeps its upload history. Select one or more channels, then press **Upload selected channels**. Shorts get a `#Shorts` tag automatically.

![Dashboard playing a rendered Short, with a channel list and upload button](docs/images/dashboard.png)

### Connect a YouTube channel

1. In the [Google Cloud Console](https://console.cloud.google.com/), create a project and enable **YouTube Data API v3**.
2. Set up the OAuth consent screen and add your Google account as a test user.
3. Create an OAuth client ID of type **Desktop app** and download its JSON file.
4. In the **Channels** tab, add a channel, press **Import secret** and choose that file, then press **Sign in**.

![Channels tab with two channels](docs/images/channels.png)

Uploads are **unlisted** by default. YouTube may keep videos private if they come from an API project it hasn't verified.

> **Keep your credentials private.** Client secrets and sign-in tokens are stored unencrypted in `data/secrets/`. Git ignores that folder. Don't share it.

## Settings

![Settings tab](docs/images/settings.png)

| Setting | Options |
| --- | --- |
| SD model | DreamShaper 8 (default), SD-Turbo (fastest), Realistic Vision V5.1 |
| FFmpeg encoder | `h264_nvenc` (default). Falls back to `libx264` if it fails |
| Upload privacy | Unlisted (default), private, public |
| Default voices | One for English, one for Hindi |

## Project layout

```text
app.py                 Starts the app
examples/              Sample scenes
src/ytbot/
  schema.py            Reads and checks the scenes JSON
  tts.py               Narration and scene timing
  images.py            Stable Diffusion images
  render.py            Motion, fades and encoding
  pipeline.py          Runs one job from start to finish
  queue_worker.py      Background queue, one job at a time
  store.py             SQLite: jobs, videos, channels, uploads
  youtube_api.py       Google sign-in and resumable uploads
  ui/                  The five tabs (PyQt6)
```

The app creates `data/`, `output/`, `temp/` and `failed/` when it runs. Git ignores them.

## Troubleshooting

| Problem | Try this |
| --- | --- |
| `voiceover duration ... outside ...` | Lengthen or shorten the narration, or switch mode |
| Rendering is very slow | Run `python -c "import torch; print(torch.cuda.is_available())"`. If it prints `False`, reinstall the CUDA build of PyTorch |
| GPU runs out of memory | Close other GPU apps, or switch to SD-Turbo |
| The video won't play in the app | Press **Open in Windows player** |
| The app is still running after you close it | It's in the system tray. Right-click its icon and choose **Quit** |
| "Video file missing on disk" | The library stores full paths, so moving the project folder breaks older entries. The files are still in `output/` |

Built with PyQt6, Diffusers, edge-tts, MoviePy, FFmpeg and the YouTube Data API.
