
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
VIDEO_SCRIPT = ROOT / "videosteg.py"


@pytest.fixture
def video_file(tmp_path):
    """Generate a small lossless video using FFmpeg."""

    if shutil.which("ffmpeg") is None:
        pytest.skip(
            "FFmpeg is required for video tests but was not found in PATH."
        )

    if shutil.which("ffprobe") is None:
        pytest.skip(
            "FFprobe is required for video tests but was not found in PATH."
        )

    video_path = tmp_path / "cover.mkv"

    command = [
        "ffmpeg",
        "-y",
        "-f", "lavfi",
        "-i", "testsrc=size=64x64:rate=5",
        "-frames:v", "10",
        "-an",
        "-c:v", "ffv1",
        "-pix_fmt", "bgr0",
        str(video_path),
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        pytest.fail(
            "Could not generate test video:\n" + result.stderr
        )

    assert video_path.exists()
    return video_path


def test_video_embed_extract(video_file, tmp_path):

    message = "StegoScope video pytest"
    stego_path = tmp_path / "stego.mkv"
    extracted_path = tmp_path / "extracted.txt"

    # Embed
    embed_result = subprocess.run(
        [
            sys.executable,
            str(VIDEO_SCRIPT),
            str(video_file),
            "--embed",
            "--output",
            str(stego_path),
        ],
        input=f"1\n{message}\n",
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert embed_result.returncode == 0, (
        embed_result.stdout + embed_result.stderr
    )
    assert stego_path.exists()

    # Extract
    extract_result = subprocess.run(
        [
            sys.executable,
            str(VIDEO_SCRIPT),
            str(stego_path),
            "--extract",
            "--output",
            str(extracted_path),
        ],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert extract_result.returncode == 0, (
        extract_result.stdout + extract_result.stderr
    )
    assert extracted_path.exists()
    assert extracted_path.read_text(encoding="utf-8") == message


def test_video_capacity_limit(tmp_path):

    if shutil.which("ffmpeg") is None:
        pytest.skip(
            "FFmpeg is required for video tests but was not found in PATH."
        )

    if shutil.which("ffprobe") is None:
        pytest.skip(
            "FFprobe is required for video tests but was not found in PATH."
        )

    # Three small frames provide limited capacity.
    short_video = tmp_path / "short.mkv"
    output_path = tmp_path / "output.mkv"

    command = [
        "ffmpeg",
        "-y",
        "-f", "lavfi",
        "-i", "testsrc=size=16x16:rate=3",
        "-frames:v", "3",
        "-an",
        "-c:v", "ffv1",
        "-pix_fmt", "bgr0",
        str(short_video),
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        pytest.fail(
            "Could not generate capacity-test video:\n" + result.stderr
        )

    # The message is deliberately much larger than the video's capacity.
    embed_result = subprocess.run(
        [
            sys.executable,
            str(VIDEO_SCRIPT),
            str(short_video),
            "--embed",
            "--output",
            str(output_path),
        ],
        input="1\n" + ("A" * 10000) + "\n",
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert embed_result.returncode != 0
    assert "too large" in (
        embed_result.stdout + embed_result.stderr
    ).lower()
    assert not output_path.exists()

