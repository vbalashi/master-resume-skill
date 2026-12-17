"""Check visible text locally with three independent PDF engines."""
import argparse
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from itertools import zip_longest

import pymupdf
from pypdf import PdfReader


def normalized(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("checks", type=Path, help="One literal phrase per line, in reading order")
    parser.add_argument("--reference", type=Path, help="Expected complete plain text")
    args = parser.parse_args()
    phrases = [normalized(x) for x in args.checks.read_text(encoding="utf-8").splitlines() if x.strip()]
    if not phrases:
        parser.error("Provide expected phrases from the source document")
    texts = {"Poppler": subprocess.check_output(
        ["pdftotext", "-enc", "UTF-8", str(args.pdf.resolve()), "-"]).decode("utf-8")}
    with pymupdf.open(args.pdf) as doc:
        texts["MuPDF"] = "\n".join(page.get_text() for page in doc)
    texts["pypdf"] = "\n".join(page.extract_text() for page in PdfReader(args.pdf).pages)
    expected = args.reference.read_text(encoding="utf-8") if args.reference else texts["Poppler"]
    tokens = re.findall(r"\w+", normalized(expected))
    if not tokens:
        parser.error("Empty text reference")
    failed = False
    for engine, text in texts.items():
        content = normalized(text)
        words = re.findall(r"\w+", content)
        errors = []
        offset = 0
        for line, phrase in enumerate(phrases, 1):
            pos = content.find(phrase, offset)
            if pos == -1:
                errors.append(f"missing or misplaced phrase {line}")
            else:
                offset = pos + len(phrase)
        if words != tokens:
            first = next(i for i, (a, b) in enumerate(zip_longest(tokens, words), 1) if a != b)
            errors.append(f"word sequence differs at token {first}")
        if any(c == "\ufffd" or unicodedata.category(c) == "Co" for c in text):
            errors.append("replacement or private-use characters")
        failed |= bool(errors)
        print(engine, len(words), "tokens", len(phrases), "checks", ", ".join(errors) or "PASS")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
