#!/usr/bin/env python3

"""
SABnzbd - Replace underscores with dots in filenames

Install:
1. Copy script to SABnzbd's script folder
2. Run: chmod +x replace_for.py
3. In SABnzbd, go to Config > Categories
4. Assign replace_for.py to the desired category
"""

import os
import sys
from pathlib import Path


def main() -> int:
    directory = os.environ.get("SAB_COMPLETE_DIR")
    if not directory or not (target_dir := Path(directory)).is_dir():
        print("SAB_COMPLETE_DIR must point to an existing directory.")
        return 1

    for source in target_dir.glob("*_*"):
        new_name = source.name.replace("_", ".")
        try:
            source.rename(source.with_name(new_name))
        except (OSError, ValueError) as error:
            print(f"Failed to rename {source.name}: {error}")
        else:
            print(f"{source.name} renamed to {new_name}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
