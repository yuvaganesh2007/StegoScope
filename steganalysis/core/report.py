
from pathlib import Path
import numpy as np

from steganalysis.core.loader import load_plugins


def format_size(size):
    """Convert bytes into a human-readable file size."""

    units = ["B", "KB", "MB", "GB", "TB"]
    size = float(size)

    for unit in units:
        if size < 1024 or unit == "TB":
            return f"{size:.2f} {unit}"
        size /= 1024


def run_analysis(file_path, analysis_path, package, media_type):
    """
    Run analysis plugins and display a unified report.
    """

    file_path = Path(file_path)

    print("\nStegoScope | Steganalysis Report\n")

    print(f"File       : {file_path.name}")
    print(f"Type       : {media_type.title()}")

    try:
        print(f"Size       : {format_size(file_path.stat().st_size)}")
    except OSError:
        print("Size       : Unavailable")

    # Load analysis plugins
    try:
        plugins = load_plugins(package)
    except Exception as error:
        print(f"\nUnable to load analysis plugins: {error}")
        return

    if not plugins:
        print("\nNo analysis plugins available.")
        return

    print("\nAnalysis Results\n")

    suspicious_count = 0
    passed_count = 0
    failed_count = 0

    for plugin in plugins:
        name = plugin.name.replace("_", " ").title()

        try:
            result = plugin.analyze(str(analysis_path))

            if not isinstance(result, dict) or not isinstance(
                result.get("suspicious"), (bool, np.bool_)
            ):
                raise ValueError("Invalid result returned by plugin")

            if bool(result["suspicious"]):
                status = "Suspicious"
                suspicious_count += 1
            else:
                status = "Normal"
                passed_count += 1

            print(f"{name:<22} {status}")

        except Exception as error:
            failed_count += 1
            print(f"{name:<22} Error: {error}")

    # Final summary
    total = len(plugins)
    successful = suspicious_count + passed_count

    if suspicious_count > 0:
        verdict = "Potential steganographic indicators"
    elif successful == 0:
        verdict = "Inconclusive - no tests completed"
    elif failed_count > 0:
        verdict = "Incomplete - some tests failed"
    else:
        verdict = "No suspicious indicators detected"

    print("\nSummary")
    print(f"Tests completed     : {successful}/{total}")
    print(f"Suspicious results  : {suspicious_count}")
    print(f"Failed tests        : {failed_count}")

    print(f"\nAssessment          : {verdict}")

    print("\nNote: Statistical analysis cannot conclusively confirm")
    print("the presence or absence of hidden data.")

