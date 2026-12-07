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
parser.add_argument("file", help="image file to handle")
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

def imgExtract(image):
    path=str(image)
    img=Image.open(image).convert("RGB")
    pixel_array=np.asarray(img)
    new_pixel_array=pixel_array.copy()
    shape=pixel_array.shape
    i=0
    j=0
    data=""
    while True:
        if i>=shape[1]-2:
            j+=1
            i=0
        trash_arr=np.append(pixel_array[j,i],pixel_array[j,i+1], axis=0)
        pixarr=np.append(trash_arr, pixel_array[j,i+2], axis=0)
        i+=3
        bin_arr=['0','0','0','0','0','0','0','0']
        for k in range(0,8):
            if pixarr[k]%2==0:
                bin_arr[k]='0'
            else:
                bin_arr[k]='1'
        fin_bin_arr="".join(bin_arr)
        int_bin=int(fin_bin_arr, 2)
        char=chr(int_bin)
        data=data+char
        if (pixarr[-1]%2==1):
            break
        
    return data

def imgEmbed(image, data):
    path=str(image)
    img=Image.open(image).convert("RGB")
    pixel_array=np.asarray(img)
    new_pixel_array=pixel_array.copy()
    shape=pixel_array.shape
    i=0
    j=0
    for char in data:
        if i>=shape[1]-2:
            j+=1
            i=0
        trash_arr=np.append(pixel_array[j,i],pixel_array[j,i+1], axis=0)
        pixarr=np.append(trash_arr, pixel_array[j,i+2], axis=0)
        ascii_val=ord(char)
        binary=format(ascii_val,' 08b')
        bin_str="0"+str(binary)[1:]
        k=0
        for digit in bin_str:
            if digit=='0':
                if pixarr[k]%2==1:
                    pixarr[k]-=1
            else:
                if pixarr[k]%2==0:
                    pixarr[k]+=1
            k+=1
            if(pixarr[-1]%2==1):
                pixarr[-1]-=1
        new_pixel_array[j,i]=pixarr[0:3]
        new_pixel_array[j,i+1]=pixarr[3:6]
        new_pixel_array[j,i+2]=pixarr[6:9]
        i+=3
    if new_pixel_array[j,i-1,-1]%2==0:
        new_pixel_array[j,i-1,-1]+=1

    output_image=Image.fromarray(new_pixel_array)
    
    return output_image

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

def get_keyframe_numbers(video_path):
    cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "frame=key_frame",
        "-of", "csv=p=0",
        str(video_path)
    ]

    result = subprocess.run(cmd,capture_output=True,text=True,check=True)

    keyframe_numbers = []

    for frame_number, line in enumerate(result.stdout.splitlines(), start=1):

        value = line.strip().split(",")[0]

        if value == "1":
            keyframe_numbers.append(frame_number)

    return keyframe_numbers

temp_dir = tempfile.TemporaryDirectory(prefix="stegoscope_")
p = Path(temp_dir.name)

sorted_files = []
count_kf = 0

if args.embed or args.extract:
    try:
        extract_frames(args.file, p)

        kf_numbers = get_keyframe_numbers(args.file)

        sorted_files = [
            p / f"frame_{n:06d}.png"
            for n in kf_numbers
            if (p / f"frame_{n:06d}.png").exists()
        ]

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
    data=''
    for i in range(0,count_kf):
        path=os.path.join(p,sorted_files[i])
        data+=imgExtract(path)

    output_path = None
    used_fallback = False

    try:
        output_path, used_fallback = prepare_output_path(args.output,".txt",
            f"{Path(args.file).stem}_extracted.txt")

        with open(output_path, "w", encoding="utf-8") as file:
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
        with open(input_path, "r") as file:
            data=file.read()
    else:
        print("Invalid choice is selected")
        if args.verbose:
            print("Aborting...")
        sys.exit(1)

    if count_kf<2:
        print("Error: At least two keyframes are requires for embedding.")
        sys.exit(1)

    chunk_no = len(data) // (count_kf - 1)

    data_chunks = []

    for i in range(count_kf - 1):
        data_chunks.append(data[i * chunk_no:(i + 1) * chunk_no])

    data_chunks.append(data[(count_kf - 1) * chunk_no:])

    for i in range(count_kf):
        path = sorted_files[i]
        new_image = imgEmbed(path, data_chunks[i])
        new_image.save(path)

    if args.verbose:
        print("Data embedded successfully into the video")
    
    output_path = None
    used_fallback = False

    try:
        output_path, used_fallback = prepare_output_path(args.output,".mp4",
            f"{Path(args.file).stem}_embedded.mp4")

        if args.verbose:
            print("Saving embedded video...")

        cmd = [
            "ffmpeg",
            "-y",
            "-framerate", "30",
            "-i", str(p / "frame_%06d.png"),
            "-start_number", "1",
            "-c:v", "libx264",
            "-crf", "0",
            "-pix_fmt", "yuv444p",
            str(output_path)
        ]

        subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,check=True)

        print(f"Embedded video successfully saved to: {output_path}")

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
    print("Analysis selected")
    plugins=[]
    plugins=load_plugins(steganalysis.plugins.video)
    for plugin in plugins:
        result=plugin.analyze(args.file)
        print(plugin.name, "->", result)

