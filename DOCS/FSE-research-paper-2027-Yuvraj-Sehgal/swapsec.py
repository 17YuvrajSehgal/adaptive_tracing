#!/usr/bin/env python3
"""Swap one section of main.tex for a replacement file.

    python swapsec.py newsec3.tex "Problem Formulation" "The Controller"

Written as a file because the content is full of backslashes and bash heredocs
mangle them.
"""
import pathlib
import sys

BS = chr(92)
here = pathlib.Path(__file__).parent
tex = here / "main.tex"
src, from_sec, to_sec = sys.argv[1], sys.argv[2], sys.argv[3]

new = (here / src).read_text(encoding="utf-8").rstrip() + "\n\n"
s = tex.read_text(encoding="utf-8")

start = s.index(BS + "section{" + from_sec + "}")
banner = "% =====================================================================\n"
if s[start - len(banner):start] == banner:
    start -= len(banner)

end = s.index(BS + "section{" + to_sec + "}")
if s[end - len(banner):end] == banner:
    end -= len(banner)

old = len(s[start:end].split())
tex.write_text(s[:start] + new + s[end:], encoding="utf-8")
print(f"{from_sec}: {old} -> {len(new.split())} words")
