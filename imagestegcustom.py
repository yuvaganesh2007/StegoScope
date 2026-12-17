import numpy as np
import os
from pathlib import Path
from PIL import Image
import argparse
import sys
import subprocess
import tempfile
from steganalysis.core.loader import load_plugins
import steganalysis.plugins.image

parser=argparse.ArgumentParser()
parser.add_argument("file", help="image file to handle")
parser.add_argument("--output", "-o",help="path where the output file  will be saved")
parser.add_argument("--extract","-e", action="store_true", help="choose to extract")
parser.add_argument("--embed", "-E", action="store_true", help="to embed data into the file")
parser.add_argument("--analyze", "-a", action="store_true", help="to analyze the file")

group=parser.add_mutually_exclusive_group()
group.add_argument("-v", "--verbose", action="store_true")
group.add_argument("-q", "--quiet", action="store_true")

args=parser.parse_args()

if (args.extract or args.embed) and not args.output:
    parser.error("--output is required for embed and extract")

if args.analyze and args.output:
    parser.error("--output cannot be used with analyze")

path=str(args.file)
img=Image.open(args.file)
pixel_array=np.asarray(img)
new_pixel_array=pixel_array.copy()
shape=pixel_array.shape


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
        suffix = expected_suffix
        counter = 0

        while True:
            if counter == 0:
                candidate = default_dir / f"{stem}{suffix}"
            else:
                candidate = default_dir / f"{stem}_{counter}{suffix}"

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
        raise IsADirectoryError(
            f"Output path is a directory, not a file: {output_path}"
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)

    return output_path, False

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


if(args.extract):
    if args.verbose:
        print("Extraction of hidden data is selected(custom method)")
        print("Processing...")
    i=0
    j=0
    data=""
    eod_found=False

    while j<shape[0]:
        if i>=shape[1]-2:
            j+=1
            i=0
            continue
        trash_arr=np.append(pixel_array[j,i],pixel_array[j,i+1], axis=0)
        pixarr=np.append(trash_arr, pixel_array[j,i+2], axis=0)
        
        bin_arr=['0']*8
        for k in range(1,9):
            if pixarr[k]%2==0:
                bin_arr[k-1]='1'
            else:
                bin_arr[k-1]='0'
        fin_bin_arr="".join(bin_arr)
        int_bin=int(fin_bin_arr, 2)
        char=chr(int_bin)
        data=data+char
        if (pixarr[0]%2==1):
            eod_found=True
            break
        i+=3

    if not eod_found:
        print("ERROR: No valid embedded data found in the image(custom method).")
        sys.exit(1)

    output_path = None
    used_fallback = False

    try:
        output_path, used_fallback = prepare_output_path(args.output,".txt",
            f"{Path(args.file).stem}_extracted(c).txt")

        with open(output_path, "w", encoding="utf-8") as file:
            file.write(data)

        print(f"Extracted data successfully saved to: {output_path}")

    except PermissionError:
        print(f"ERROR: Permission denied while saving to '{args.output}'.")

        if used_fallback and output_path is not None:
            output_path.unlink(missing_ok=True)
        sys.exit(1)

    except (OSError, ValueError) as e:
        print(f"ERROR: Unable to save extracted data: {e}")

        if used_fallback and output_path is not None:
            output_path.unlink(missing_ok=True)
        sys.exit(1)

elif(args.embed):
    if args.verbose:
        print("Embedding data into image is selected(custom method)...")
    print("Choices for inputting data:\n1. Input from keyboard(type the data)\n2. Input from a file")
    input_type=int(input("Enter the type of input of data: "))
    if input_type==1:
        data=input("Enter the data to embed into the image file: ")
    elif input_type==2:
        input_path=input("Enter the path of the input data file:")
        with open(input_path, "r") as file:
            data=file.read()
    else:
        print("Invalid choice is selected")
        if args.verbose:
            print("Aborting...")
        sys.exit(1)

    available_capacity=shape[0]*(shape[1]//3)
    if((len(data)*8)>available_capacity):
        print("ERROR: The input data is too long to embed into the given image")
        if args.verbose:
            print("Aborting...")
        sys.exit(1)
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
        k=1
        for digit in bin_str:
            if digit=='0':
                if (pixarr[k]%2==0):
                    pixarr[k]+=1
            else:
                if (pixarr[k]%2!=0):
                    pixarr[k]-=1
            k+=1
            if(pixarr[0]%2==1):
                pixarr[0]-=1
        new_pixel_array[j,i]=pixarr[0:3]
        new_pixel_array[j,i+1]=pixarr[3:6]
        new_pixel_array[j,i+2]=pixarr[6:9]
        i+=3
    if new_pixel_array[j,i-3,0]%2==0:
        new_pixel_array[j,i-3,0]+=1

    output_image=Image.fromarray(new_pixel_array)
    if args.verbose:
        print("Data embedded successfully into the image")
    
    output_path = None
    used_fallback = False

    try:
        output_path, used_fallback = prepare_output_path(args.output,".png",
            f"{Path(args.file).stem}_embedded(c).png")

        if args.verbose:
            print("Saving...")

        output_image.save(output_path)

        print(f"Embedded image saved to: {output_path}")
        
        try:
            verify_embedded_output(output_path, data)

        except (RuntimeError, ValueError, OSError) as e:
            print(f"\n[VERIFICATION FAILED] {e}")
            print("WARNING: The output file was saved, but its payload "
                  "could not be verified.")
            sys.exit(1)

        print("\nCustom image embedding and verification "
              "completed successfully.")

    except PermissionError:
        print(f"ERROR: Permission denied while saving to '{args.output}'.")

        if used_fallback and output_path is not None:
            output_path.unlink(missing_ok=True)
        sys.exit(1)

    except (OSError, ValueError) as e:
        print(f"ERROR: Unable to save embedded image: {e}")

        if used_fallback and output_path is not None:
            output_path.unlink(missing_ok=True)
        sys.exit(1)

elif(args.analyze):
    from steganalysis.core.report import run_analysis

    run_analysis(
        file_path=args.file,
        analysis_path=args.file,
        package=steganalysis.plugins.image,
        media_type="IMAGE"
    ) 
