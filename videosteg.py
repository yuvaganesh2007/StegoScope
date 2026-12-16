import numpy as np
from PIL import Image
import argparse
import sys
import subprocess
import os
import re
import tempfile
from pathlib import Path
from steganalysis.core.loader import load_plugins
import steganalysis.plugins.video

parser=argparse.ArgumentParser()
parser.add_argument("file", help="video file to handle")
parser.add_argument("--extract","-e", action="store_true", help="choose to extract")
parser.add_argument("--embed", "-E", action="store_true", help="to embed data into the file")
parser.add_argument("--analyze", "-a", action="store_true", help="to analyze the file")
parser.add_argument("--output", "-o",help="path where the output file should be saved")
group=parser.add_mutually_exclusive_group()
group.add_argument("-v", "--verbose", action="store_true")
group.add_argument("-q", "--quiet", action="store_true")

args=parser.parse_args()

if (args.embed or args.extract) and not args.output:
    parser.error("--output is required for embed and extract operations")

if args.analyze and args.output:
    parser.error("--output cannot be used with analyze")

def prepare_output_path(output, expected_suffix, default_filename):
    output_path = Path(output).expanduser()
    if output_path.suffix.lower() != expected_suffix:

        print(
            f"WARNING: Invalid output extension '{output_path.suffix}'. "
            f"Expected '{expected_suffix}'."
        )
        print("Saving the file to the default output directory instead.")

        default_dir = Path("outputs")
        default_dir.mkdir(parents=True, exist_ok=True)

        stem = Path(default_filename).stem
        counter = 0

        while True:
            if counter == 0:
                candidate = default_dir / f"{stem}{expected_suffix}"
            else:
                candidate=default_dir / f"{stem}_{counter}{expected_suffix}"

            try:
                with candidate.open("x"):
                    pass

                output_path = candidate
                break

            except FileExistsError:
                counter += 1

        print(f"Fallback output location: {output_path}")
        return output_path, True

    if output_path.exists() and output_path.is_dir():
        raise IsADirectoryError(f"Output path is a directory, not a file: {output_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    return output_path, False

def cleanup_failed_fallback(output_path, used_fallback):
    if used_fallback and output_path is not None:
        try:
            output_path.unlink(missing_ok=True)
        except OSError:
            pass

def verify_embedded_output(output_path, expected_data):

    expected_bytes = (
        expected_data.encode("utf-8")
        if isinstance(expected_data, str)
        else expected_data
    )

    with tempfile.TemporaryDirectory(prefix="stegoscope_verify_") as temp_dir:

        extracted_path = Path(temp_dir) / "verified.txt"

        command = [sys.executable,str(Path(__file__).resolve()),
            str(output_path),"--extract","--output",str(extracted_path)]

        result = subprocess.run(command,capture_output=True,text=True)

        if result.returncode != 0:
            raise RuntimeError("Extraction failed during verification.\n"
                + result.stderr)

        if not extracted_path.exists():
            raise RuntimeError(
                "Verification failed: extracted data file was not created.")

        extracted_data = extracted_path.read_bytes()

        if extracted_data != expected_bytes:
            raise ValueError(
                "Verification failed: extracted data does not match "
                "the original input data."
            )

        print("\n[VERIFICATION SUCCESSFUL]")
        print("The extracted data matches the original input.")
        print("The embedded payload was recovered successfully.")

def get_video_fps(video_path):
    cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=avg_frame_rate",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(video_path)
    ]

    result = subprocess.run(cmd,capture_output=True,text=True,check=True)
    fps = result.stdout.strip()
    if not fps or fps == "0/0":
        return "30"

    return fps


def imgExtract(image):
    img = Image.open(image).convert("RGB")
    pixel_array = np.asarray(img, dtype=np.uint8)

    flat = pixel_array.reshape(-1)

    # First 32 bits contain the payload length
    header_bits = flat[:32] & 1
    header_bytes = np.packbits(header_bits).tobytes()

    data_length = int.from_bytes(header_bytes, byteorder="big")

    capacity = (flat.size - 32) // 8

    if data_length > capacity:
        raise ValueError(f"Invalid frame payload length: {data_length}")

    # Extract exactly the specified number of bytes
    payload_bits = flat[32:32 + data_length * 8] & 1

    payload = np.packbits(payload_bits).tobytes()

    return payload


def imgEmbed(image, data):
    img = Image.open(image).convert("RGB")

    pixel_array = np.asarray(img, dtype=np.uint8)
    shape = pixel_array.shape

    flat = pixel_array.copy().reshape(-1)

    capacity = (flat.size - 32) // 8

    if len(data) > capacity:
        raise ValueError("ERROR: Input data is too large to embed in the given video file.")

    # Store payload length in the first 32 bits
    header = np.frombuffer(
        len(data).to_bytes(4, byteorder="big"),
        dtype=np.uint8
    )

    header_bits = np.unpackbits(header)

    # Convert payload bytes into bits
    payload_bits = np.unpackbits(np.frombuffer(data, dtype=np.uint8))

    # Combine header and payload
    all_bits = np.concatenate((header_bits, payload_bits))

    # Modify only the LSBs
    flat[:len(all_bits)] = ((flat[:len(all_bits)] & 254) | all_bits)

    new_pixel_array = flat.reshape(shape)

    return Image.fromarray(new_pixel_array)


def extract_frames(video_path, out_dir):
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-i", str(video_path),
        "-vsync", "0",
        "-start_number", "1",
        str(Path(out_dir) / "frame_%06d.png")
    ]
    subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,check=True)

temp_dir = tempfile.TemporaryDirectory(prefix="stegoscope_")
p = Path(temp_dir.name)

sorted_files = []
count_kf = 0

if args.embed or args.extract:
    try:
        
        extract_frames(args.file, p)
        sorted_files = sorted(p.glob("frame_*.png"))

        count_kf = len(sorted_files)

        if count_kf == 0:
            raise ValueError("No keyframes were found in the input video.")

    except FileNotFoundError:
        print("ERROR: FFmpeg or FFprobe executable was not found.")
        sys.exit(1)

    except subprocess.CalledProcessError:
        print("ERROR: Failed to extract frames or detect keyframes.")
        sys.exit(1)

    except (OSError, ValueError) as e:
        print(f"ERROR: {e}")
        sys.exit(1)

if(args.extract):
    if args.verbose:
        print("Extraction of hidden data is selected")
        print("Processing...")

    data=bytearray()
    try:
        for frame_path in sorted_files:
            frame_data = imgExtract(frame_path)
            data.extend(frame_data)

    except (ValueError, OSError) as e:
        print("ERROR: No valid embedded data found in the video file.")
        sys.exit(1)

    data=bytes(data)

    if not data:
        print("ERROR: No valid embedded data found in the video file.")
        sys.exit(1)

    output_path = None
    used_fallback = False

    try:
        output_path, used_fallback = prepare_output_path(args.output,".txt",
            f"{Path(args.file).stem}_extracted.txt")

        with open(output_path, "wb") as file:
            file.write(data)

        print(f"Extracted data successfully saved to: {output_path}")

    except PermissionError:
        print(f"ERROR: Permission denied while saving to '{args.output}'.")
        cleanup_failed_fallback(output_path, used_fallback)
        sys.exit(1)

    except (OSError, ValueError) as e:
        print(f"ERROR: Unable to save extracted data: {e}")
        cleanup_failed_fallback(output_path, used_fallback)
        sys.exit(1)

elif(args.embed):
    if args.verbose:
        print("Embedding data into video is selected...")
    print("Choices for inputting data:\n1. Input from keyboard(type the data)\n2. Input from a file")
    input_type=int(input("Enter the type of input of data: "))
    if input_type==1:
        data=input("Enter the data to embed into the video file: ")
    elif input_type==2:
        input_path=input("Enter the path of the input data file:")
        with open(input_path, "r", encoding="utf-8") as file:
            data=file.read()
    else:
        print("Invalid choice is selected")
        if args.verbose:
            print("Aborting...")
        sys.exit(1)

    if count_kf<2:
        print("Error: At least two keyframes are requires for embedding.")
        sys.exit(1)

    data_bytes = data.encode("utf-8")
    first_frame = np.asarray(Image.open(sorted_files[0]).convert("RGB"))
    capacity = (first_frame.size - 32) // 8

    if capacity <= 0:
        raise ValueError("Video frames are too small for embedding.")

    total_capacity = capacity * count_kf

    if len(data_bytes) > total_capacity:
        raise ValueError("ERROR: Input data is too large to embed in the given video file.")

    for i, frame_path in enumerate(sorted_files):
        start = i * capacity
        end = start + capacity
        data_chunk = data_bytes[start:end]
        new_image = imgEmbed(frame_path, data_chunk)
        new_image.save(frame_path, format="PNG")


    if args.verbose:
        print("Data embedded successfully into the video")
    
    output_path = None
    used_fallback = False

    try:
        output_path, used_fallback = prepare_output_path(args.output,".mkv",
            f"{Path(args.file).stem}_embedded.mkv")

        if args.verbose:
            print("Saving embedded video...")

        
        fps = get_video_fps(args.file)

        cmd = [
            "ffmpeg",
            "-y",

            # Reconstructed PNG frames
            "-framerate", fps,
            "-start_number", "1",
            "-i", str(p / "frame_%06d.png"),

            # Original video, used to retain its audio
            "-i", str(args.file),

            # Map reconstructed video and original audio
            "-map", "0:v:0",
            "-map", "1:a?",

            # Lossless video encoding
            "-c:v", "ffv1",
            "-level", "3",
            "-pix_fmt", "bgr0",

            # Preserve original audio without re-encoding
            "-c:a", "copy",

            # Retain original metadata
            "-map_metadata", "1",

            str(output_path)
        ]

        subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,check=True)

        print(f"Embedded video saved to: {output_path}")

        try:
            verify_embedded_output(output_path, data_bytes)

        except (RuntimeError, ValueError, OSError) as e:
            print(f"\n[VERIFICATION FAILED] {e}")
            print("WARNING: The output video was saved, but its payload "
                  "could not be verified.")
            sys.exit(1)

        print("\nVideo embedding and verification completed successfully.")

    except FileNotFoundError:
        print("ERROR: FFmpeg executable was not found.")
        cleanup_failed_fallback(output_path, used_fallback)
        sys.exit(1)

    except PermissionError:
        print(f"ERROR: Permission denied while saving to '{args.output}'.")
        cleanup_failed_fallback(output_path, used_fallback)
        sys.exit(1)

    except subprocess.CalledProcessError as e:
        print(f"ERROR: FFmpeg failed to generate the video. Exit code: {e.returncode}")
        cleanup_failed_fallback(output_path, used_fallback)
        sys.exit(1)

    except (OSError, ValueError) as e:
        print(f"ERROR: Unable to save embedded video: {e}")
        cleanup_failed_fallback(output_path, used_fallback)
        sys.exit(1)

elif(args.analyze):
    from steganalysis.core.report import run_analysis

    run_analysis(
        file_path=args.file,
        analysis_path=args.file,
        package=steganalysis.plugins.video,
        media_type="VIDEO"
    )

