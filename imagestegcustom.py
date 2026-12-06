import numpy as np
import os
from pathlib import Path
from PIL import Image
import argparse
import sys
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

def prepare_output_path(output):
    output_path = Path(output).expanduser()

    if output_path.exists() and output_path.is_dir():
        raise IsADirectoryError(
            f"Output path is a directory, not a file: {output_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    return output_path

if(args.extract):
    if args.verbose:
        print("Extraction of hidden data is selected(custom method)")
        print("Processing...")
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
            break
    try:
        output_path = prepare_output_path(args.output)

        with open(output_path, "w", encoding="utf-8") as file:
            file.write(data)

        print(f"Extracted data successfully saved to: {output_path}")

    except PermissionError:
        print(f"Error: Permission denied while saving to '{args.output}'.")
        sys.exit(1)

    except (OSError, ValueError) as e:
        print(f"Error: Unable to save extracted data: {e}")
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

    if((len(data)*8)>(shape[0]*shape[1]*shape[2])):
        print("The data is too long to embed into the image given")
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
    try:
        output_path = prepare_output_path(args.output)
    
        if args.verbose:
            print("Saving...")

        output_image.save(output_path)

        print(f"Embedded image successfully saved to: {output_path}")

    except PermissionError:
        print(f"Error: Permission denied while saving to '{args.output}'.")
        sys.exit(1)

    except (OSError, ValueError) as e:
        print(f"Error: Unable to save embedded image: {e}")
        sys.exit(1)

elif(args.analyze):
    print("Analysis selected")
    plugins=[]
    plugins=load_plugins(steganalysis.plugins.image)
    for plugin in plugins:
        result=plugin.analyze(args.file)
        print(plugin.name, "->", result)

