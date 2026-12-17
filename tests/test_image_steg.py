
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]

IMAGE_SCRIPTS = ["imagesteg.py", "imagestegcustom.py"]

@pytest.fixture
def cover_image(tmp_path):
    image_path = tmp_path / "cover.png"

    image = Image.new(
        "RGB",
        (300, 300),
        color=(120, 150, 180)
    )

    image.save(image_path)
    return image_path


@pytest.mark.parametrize("script", IMAGE_SCRIPTS)
def test_image_embed_extract(script, cover_image, tmp_path):

    message = "StegoScope pytest test"

    stego_path = tmp_path / "stego.png"
    extracted_path = tmp_path / "extracted.txt"

    script_path = ROOT / script

    # Embed
    embed_result = subprocess.run(
        [
            sys.executable,
            str(script_path),
            str(cover_image),
            "--embed",
            "--output",
            str(stego_path)
        ],
        input=f"1\n{message}\n",
        capture_output=True,
        text=True,
        cwd=ROOT
    )

    assert embed_result.returncode == 0, embed_result.stderr
    assert stego_path.exists()

    # Extract
    extract_result = subprocess.run(
        [
            sys.executable,
            str(script_path),
            str(stego_path),
            "--extract",
            "--output",
            str(extracted_path)
        ],
        capture_output=True,
        text=True,
        cwd=ROOT
    )

    assert extract_result.returncode == 0, extract_result.stderr
    assert extracted_path.exists()
    assert extracted_path.read_text(encoding="utf-8") == message


@pytest.mark.parametrize("script", IMAGE_SCRIPTS)
def test_image_capacity_limit(script, tmp_path):

    image_path = tmp_path / "small.png"
    output_path = tmp_path / "output.png"

    # A 3x3 RGB image has insufficient capacity
    # for the four-character message in both implementations.
    image = Image.new("RGB", (3, 3), color=(100, 100, 100))
    image.save(image_path)

    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / script),
            str(image_path),
            "--embed",
            "--output",
            str(output_path)
        ],
        input="1\nABCD\n",
        capture_output=True,
        text=True,
        cwd=ROOT
    )

    assert result.returncode != 0
    assert not output_path.exists()

