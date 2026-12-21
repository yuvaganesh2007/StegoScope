# StegoScope
### Universal Steganography and Steganalysis Tool

StegoScope is a Python-based command-line application that allows users to hide and extract text messages from images, audio files, and videos. It also provides automatic file-type detection and statistical steganalysis to identify potential indicators of hidden data.

## Features

- **Image Steganography:** Standard and custom LSB-based embedding and extraction.
- **Audio Steganography:** Embedding and extraction using audio sample manipulation.
- **Video Steganography:** Embedding and extraction through frame-by-frame processing.
- **Automatic File Detection:** Identifies media types using file signatures (magic numbers).
- **Capacity Validation:** Checks payload size before embedding.
- **Automatic Verification:** Extracts embedded data and compares it with the original.
- **Steganalysis:** Statistical analysis using multiple techniques.
- **Structured Reports:** Displays analysis results, suspicious findings and failed tests.
- **Automated Testing:** Pytest-based tests for image, audio and video operations.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application |
| NumPy | Array and sample manipulation |
| Pillow | Image processing |
| Wave | WAV audio handling |
| FFmpeg / FFprobe | Audio and video processing |
| Pytest | Automated testing |

## Project Structure

```text
StegoScope/
├── detect.py
├── imagesteg.py
├── imagestegcustom.py
├── audiosteg.py
├── videosteg.py
│
├── steganalysis/
│   ├── core/
│   │   ├── base.py
│   │   ├── loader.py
│   │   └── report.py
│   └── plugins/
│       ├── image/
│       ├── audio/
│       └── video/
│
├── tests/
│   ├── test_image_steg.py
│   ├── test_audio_steg.py
│   └── test_video_steg.py
│
├── requirements.txt
├── .gitignore
└── README.md
```

## How It Works

### Steganography

StegoScope uses Least Significant Bit (LSB) manipulation to embed text into media files.

- **Images:** Modifies pixel-channel LSBs to store binary text data. Supports standard and custom implementations.
- **Audio:** Embeds binary text data into audio samples after conversion to WAV format.
- **Video:** Extracts individual frames, embeds data across the frames, and reconstructs the video using FFmpeg and lossless FFV1 encoding.

Extraction reverses the respective embedding process and uses end-of-data indicators or frame payload-length headers to recover the hidden message.

The application also validates embedding capacity and automatically verifies the generated output by extracting and comparing the embedded message.

### Automatic File Detection

`detect.py` identifies the input media type using file signatures and launches the appropriate image, audio or video processing script.

### Steganalysis

StegoScope uses a plugin-based architecture to perform statistical analysis.

| Technique | Media |
|---|---|
| LSB Histogram Analysis | Image |
| Chi-Square Analysis | Image |
| RS Analysis | Image |
| LSB Analysis | Audio |
| LSB Analysis | Video |

The analysis system consists of:
- `base.py` – Defines the plugin interface.
- `loader.py` – Dynamically loads analysis plugins.
- `report.py` – Executes analysis and generates a unified report.

Reports include individual test results, completed tests, suspicious findings, failed tests and an overall assessment.

*Steganalysis results are statistical indicators and do not conclusively prove the presence or absence of hidden data.*

## Installation

### Prerequisites

- Python and pip
- FFmpeg and FFprobe

Install FFmpeg separately: https://ffmpeg.org/download.html

### Setup

Clone the repository:

```bash
git clone https://github.com/yuvaganesh2007/StegoScope.git
cd StegoScope
```

Create and activate a virtual environment.

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

**Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Usage

StegoScope can be operated through `detect.py` or by directly executing individual scripts.

### Automatic Detection

**Embed:**
```bash
python detect.py input.png embed -o output.png
```

**Extract:**
```bash
python detect.py output.png extract -o extracted.txt
```

**Analyze:**
```bash
python detect.py input.png analyze
```

**Use custom image embedding:**
```bash
python detect.py input.png embed --custom -o output.png
```

### Direct Execution

| Operation | Command |
|---|---|
| Image embedding | `python imagesteg.py input.png --embed -o output.png` |
| Image extraction | `python imagesteg.py output.png --extract -o extracted.txt` |
| Custom image embedding | `python imagestegcustom.py input.png --embed -o output.png` |
| Audio embedding | `python audiosteg.py input.wav --embed -o output.wav` |
| Audio extraction | `python audiosteg.py output.wav --extract -o extracted.txt` |
| Video embedding | `python videosteg.py input.mp4 --embed -o output.mkv` |
| Video extraction | `python videosteg.py output.mkv --extract -o extracted.txt` |

Use `--analyze` instead of `--embed` or `--extract` for steganalysis with the respective script.

During embedding, text can be entered directly or provided through an existing text file.

## Automated Testing

StegoScope uses pytest to test embedding, extraction and capacity validation.

| Test File | Coverage |
|---|---|
| `test_image_steg.py` | Image embedding, extraction and capacity validation |
| `test_audio_steg.py` | Audio embedding, extraction and error handling |
| `test_video_steg.py` | Video embedding, extraction and capacity validation |

Run all tests:

```bash
python -m pytest -v
```

Run an individual test module:

```bash
python -m pytest tests/test_image_steg.py -v
```

Audio and video tests require the relevant FFmpeg tools.

## Limitations

- Currently supports text-based steganography.
- Image implementations use 8-bit character encoding and end-of-data indicators.
- Audio extraction relies on an end-of-data marker.
- Video processing requires additional time and temporary storage for frame processing.
- Audio and video operations require FFmpeg; video processing also requires FFprobe.
- Statistical analysis cannot guarantee detection of all steganographic techniques.
- Successful embedding verification confirms data recovery, not undetectability.

## Author

**Yuva Ganesh**

- GitHub: [yuvaganesh2007](https://github.com/yuvaganesh2007)
- Repository: [StegoScope](https://github.com/yuvaganesh2007/StegoScope)
