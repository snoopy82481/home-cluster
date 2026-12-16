#!/usr/bin/env python3

"""
SABnzbd - Clean NZB Renamer
---------------------------
Removes common suffixes from NZB names added by bots.

Install:
1. Copy script to SABnzbd's script folder
2. Run: chmod +x clean.py
3. In SABnzbd: Config > Switches > Pre-queue user script > Select clean.py
"""

import os
import re
import sys


def clean_nzb_name(name: str) -> str:
    patterns = [
        r"(?i)-4P$",
        r"(?i)-4Planet$",
        r"(?i)-AlternativeToRequested$",
        r"(?i)-AlteZachen$",
        r"(?i)-AsRequested(-xpost)?$",
        r"(?i)-BUYMORE$",
        r"(?i)-Chamele0n$",
        r"(?i)-GEROV$",
        r"(?i)-iNC0GNiTO$",
        r"(?i)-NZBGeek$",
        r"(?i)-Obfuscated$",
        r"(?i)-Obfuscation$",
        r"(?i)-postbot$",
        r"(?i)-Rakuv[a-z0-9]*$",
        r"(?i)-RePACKPOST$",
        r"(?i)-Scrambled$",
        r"(?i)-WhiteRev$",
        r"(?i)-WRTEAM$",
        r"(?i)-CAPTCHA$",
        r"(?i)-Z0iDS3N$",
        r"(?i)\[eztv([ ._-]re)?\]$",
        r"(?i)\[TGx\](-xpost)?$",
        r"(?i)\[ettv\]$",
        r"(?i)\.mkv-xpost$",
        r"(?i)-xpost$",
        r"(?i)(-D-Z0N3|\-[^-.\n]*)(\-.{4})?$",  # Advanced obfuscation removal
    ]

    for pattern in patterns:
        name = re.sub(pattern, "", name)

    return name


def main() -> int:
    nzbname = os.environ.get("SAB_FINAL_NAME")
    if not nzbname:
        return 1

    cleaned_name = clean_nzb_name(nzbname)

    # SABnzbd expects specific output:
    print("1")  # Accept the job
    print(cleaned_name)  # New NZB name
    print("\n" * 4)  # Leave the five remaining fields empty

    return 0


if __name__ == "__main__":
    sys.exit(main())
