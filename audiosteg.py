import wave
import numpy as np
import argparse
import sys 
import tempfile
from pathlib import Path
import subprocess
from steganalysis.core.loader import load_plugins
import steganalysis.plugins.audio

def convert_to_wav(input_file, output_wav):

    cmd = [
            "ffmpeg",
            "-y",
            "-i", str(input_file) ,
            "-acodec", "pcm_s16le",
            "-ar", "44100",
            str(output_wav)
        ]
    subprocess.run(cmd,stdout=subprocess.DEVNULL,
                   stderr=subprocess.PIPE, check=True)
    
parser=argparse.ArgumentParser()

parser.add_argument("file", help="image file to handle")
parser.add_argument("--extract","-e", action="store_true", help="choose to extract hidden data")
parser.add_argument("--embed", "-E", action="store_true", help="to embed data into the file")
parser.add_argument("--analyze", "-a", action="store_true", help="to analyze the file")
parser.add_argument("--output", "-o", help="path where the output file should be saved")
group=parser.add_mutually_exclusive_group()
group.add_argument("-v", "--verbose", action="store_true")
group.add_argument("-q", "--quiet", action="store_true")

args=parser.parse_args()

if (args.embed or args.extract) and not args.output:
    parser.error("--output is required for embed and extract operations")

if args.analyze and args.output:
    parser.error("--output cannot be used with analyze")

temp_dir = tempfile.TemporaryDirectory(prefix="stegoscope_")
audiofile = Path(temp_dir.name) / "converted.wav"

try:
    convert_to_wav(args.file, audiofile)

except FileNotFoundError:
    print("ERROR: FFmpeg executable was not found.")
    sys.exit(1)

except subprocess.CalledProcessError:
    print("ERROR: FFmpeg failed to convert the input audio file.")
    sys.exit(1)

try:
    audio = wave.open(str(audiofile), "rb")
    params = audio.getparams()
    frames = audio.readframes(-1)
    sample_width = audio.getsampwidth()
    audio.close()

except (OSError, wave.Error) as e:
    print(f"ERROR: Unable to read the converted audio file: {e}")
    sys.exit(1)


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
                candidate = default_dir/f"{stem}{expected_suffix}"
            else:
                candidate = default_dir/f"{stem}_{counter}{expected_suffix}"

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

if sample_width==1:
    samples=np.frombuffer(frames, dtype=np.uint8)
elif sample_width==2:
    samples=np.frombuffer(frames, dtype=np.int16)
elif sample_width==4:
    samples=np.frombuffer(frames, dtype=np.int32)
else:
    print("Invalid sample width detected")
    if args.verbose:
        print("Aborting...")
    sys.exit(1)

EOF_marker="11111110"

if(args.extract):
    if args.verbose:
        print("Extraction of hidden data is selected")
        print("Processing...")
    bin_str=''
    k=0
    eod_found=False
    while k<len(samples):
        if samples[k]%2==0:
            bin_str+='0'
        else:
            bin_str+='1'
        k+=1
        if bin_str.endswith(EOF_marker):
            eod_found=True
            break
    
    if not eod_found:
        print("ERROR: No valid embedded data found in the audio file.")
        sys.exit(1)

    bin_fin=bin_str[:-(len(EOF_marker))]

    if len(bin_fin)%8!=0:
        print("ERROR: Embedded data is corrupted or incomplete.")
        sys.exit(1)
    i=0
    bin_list=[]
    while i<len(bin_fin):
        bin_list.append(bin_fin[i:8+i])
        i+=8
    char_list=[]
    for string in bin_list:
        int_str=int(string, 2)
        char_list.append(chr(int_str))
    data=''.join(char_list)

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
        print("Embedding data into audio file is selected...")
    print("Choices for inputting data:\n1. Input from keyboard(type the data)\n2. Input from a file")
    input_type=int(input("Enter the type of input of data: "))
    if input_type==1:
        data=input("Enter the data to embed into the audio file: ")
    elif input_type==2:
        input_path=input("Enter the path of the input data file:")
        with open(input_path, "r") as file:
            data=file.read()
    else:
        print("Invalid choice is selected")
        if args.verbose:
            print("Aborting...")
        sys.exit(1)
    bin_list=[]
    for char in data:
        ascii_val=ord(char)
        binary=format(ascii_val,' 08b')
        bin_list.append("0"+str(binary)[1:])
    bin_str=''.join(bin_list)
    bin_str+=EOF_marker
    
    if len(bin_str)>len(samples):
        print("ERROR: Input data is too large to embed int the given audio file.")
        if args.verbose:    
            print("Aborting...")
        sys.exit(1)
    new_samples=np.copy(samples)
    k=0
    for char in bin_str:
        if char=='1':
            if new_samples[k]%2==0:
                new_samples[k]+=1
        else:
            if new_samples[k]%2==1:
                new_samples[k]-=1
        k+=1
    new_frames=new_samples.tobytes()
    print("Successfully embedded data")

    output_path = None
    used_fallback = False

    try:
        output_path, used_fallback = prepare_output_path(args.output,".wav",
            f"{Path(args.file).stem}_embedded.wav")

        if args.verbose:
            print("Saving...")

        with wave.open(str(output_path), "wb") as out:
            out.setparams(params)
            out.writeframes(new_frames)

        print(f"Embedded audio saved to: {output_path}")
        
        try:
            verify_embedded_output(output_path, data)

        except (RuntimeError, ValueError, OSError) as e:
            print(f"\n[VERIFICATION FAILED] {e}")
            print("WARNING: The output file was saved, but its payload "
                  "could not be verified.")
            sys.exit(1)

        print("\nAudio embedding and verification completed successfully.")

    except PermissionError:
        print(f"ERROR: Permission denied while saving to '{args.output}'.")
        cleanup_failed_fallback(output_path, used_fallback)
        sys.exit(1)

    except (OSError, wave.Error, ValueError) as e:
        print(f"ERROR: Unable to save embedded audio: {e}")
        cleanup_failed_fallback(output_path, used_fallback)
        sys.exit(1)

elif(args.analyze):
    print("Analysis selected")
    plugins=[]
    plugins=load_plugins(steganalysis.plugins.audio)

    for plugin in plugins:
        print(f"\nRunning plugin: {plugin.name}")

        try:
            result = plugin.analyze(str(audiofile))
            print(plugin.name, "->", result)

        except Exception as e:
            print(f"ERROR in plugin {plugin.name}: {type(e).__name__}: {e}")
            raise
