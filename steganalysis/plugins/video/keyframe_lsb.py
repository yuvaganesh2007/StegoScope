import subprocess
import numpy as np
from PIL import Image
from steganalysis.core.base import StegPlugin
from pathlib import Path
import tempfile

class VideoKeyframeLSB(StegPlugin):
    name = "video_keyframe_lsb"
    media_type = "video"
    def analyze(self, path):

        with tempfile.TemporaryDirectory(prefix="stegoscope_") as temp_dir:
            frame_pattern = (Path(temp_dir) / "frame_%06d.png").as_posix()

            cmd = ["ffmpeg", "-y", "-i", str(path), "-vsync", "0", "-start_number", "1",
                   frame_pattern]
            subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                check=True
            )
            
            frame_files = sorted(Path(temp_dir).glob("frame_*.png"))        

            if not frame_files:
                raise ValueError(
                    "No frames could be extracted from the video."
                )

            total_bits = 0
            total_ones = 0

            for frame_path in frame_files:

                with Image.open(frame_path) as img:
                    arr = np.asarray(
                        img.convert("RGB")
                    ).reshape(-1)

                lsb = arr & 1

                total_ones += np.count_nonzero(lsb)
                total_bits += lsb.size

            if total_bits == 0:
                raise ValueError(
                    "No pixel data available for LSB analysis."
                )

            lsb_mean = total_ones / total_bits

            return {
                "suspicious": abs(lsb_mean - 0.5) < 0.05
            }

