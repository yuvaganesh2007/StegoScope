
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import pytest


ROOT = Path(__file__).resolve().parents[1]
AUDIO_SCRIPT = ROOT / "audiosteg.py"


@pytest.fixture
def audio_file(tmp_path):
    """Create a valid PCM WAV file with enough samples for embedding."""
    audio_path = tmp_path / "cover.wav"
    sample_rate = 44100
    sample_count = sample_rate

    samples = np.zeros(sample_count, dtype=np.int16)

    with wave.open(str(audio_path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(samples.tobytes())

    return audio_path


def require_ffmpeg():
    if shutil.which("ffmpeg") is None:
        pytest.skip(
            "FFmpeg is required for audio tests but was not found in PATH."
        )


def test_audio_embed_extract(audio_file, tmp_path):
    require_ffmpeg()

    message = "StegoScope audio pytest"
    stego_path = tmp_path / "stego.wav"
    extracted_path = tmp_path / "extracted.txt"

    # Embed
    embed_result = subprocess.run(
        [
            sys.executable,
            str(AUDIO_SCRIPT),
            str(audio_file),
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
            str(AUDIO_SCRIPT),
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


def test_audio_extract_without_payload_fails(audio_file, tmp_path):
    require_ffmpeg()

    extracted_path = tmp_path / "extracted.txt"

    result = subprocess.run(
        [
            sys.executable,
            str(AUDIO_SCRIPT),
            str(audio_file),
            "--extract",
            "--output",
            str(extracted_path),
        ],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode != 0
    assert "No valid embedded data" in result.stdout
    assert not extracted_path.exists()


def test_audio_capacity_limit(tmp_path):
    require_ffmpeg()

    # Eight samples cannot hold one character plus the 8-bit EOD marker.
    short_audio = tmp_path / "short.wav"
    output_path = tmp_path / "output.wav"

    with wave.open(str(short_audio), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(44100)
        wav_file.writeframes(
            np.zeros(8, dtype=np.int16).tobytes()
        )

    result = subprocess.run(
        [
            sys.executable,
            str(AUDIO_SCRIPT),
            str(short_audio),
            "--embed",
            "--output",
            str(output_path),
        ],
        input="1\nA\n",
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode != 0
    assert "too large" in result.stdout.lower()
    assert not output_path.exists()

