"""
Acquisition Parameters File — the file side of acquisition-parameters.json,
shared by every export port that writes it: describe a produced file
(size + SHA-256, and the SHA-256 of what an `.xz` archive holds) and write
the document atomically.
"""

import hashlib
import json
import lzma
import os
from pathlib import Path
from typing import Any, BinaryIO, Dict

from application.shared.acquisition_parameters.acquisition_conditions_dtos import ExportedFileDTO

# File extension -> format name written in data.files.
FORMATS = {".csv": "CSV", ".log": "text", ".json": "JSON"}
_BLOCK = 1 << 20


def file_format(path: Path) -> str:
    """Format name written in data.files; an `.xz` archive says what it holds: `text (xz)`."""
    if path.suffix == ".xz":
        inner = FORMATS.get(Path(path.stem).suffix)
        return f"{inner} (xz)" if inner else "xz"
    return FORMATS.get(path.suffix, path.suffix)


def _sha256(stream: BinaryIO) -> str:
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(_BLOCK), b""):
        digest.update(block)
    return digest.hexdigest()


def sha256_of(path: Path) -> str:
    with open(path, "rb") as f:
        return _sha256(f)


def decompressed_sha256(path: Path) -> str:
    """SHA-256 of the bytes an `.xz` archive decompresses to."""
    with lzma.open(path, "rb") as f:
        return _sha256(f)


def describe_file(path: Path, file_format: str) -> ExportedFileDTO:
    """Size and SHA-256 of the file; an `.xz` archive also gets the SHA-256 of its decompressed bytes."""
    return ExportedFileDTO(
        name=path.name, format=file_format, byte_size=path.stat().st_size, sha256=sha256_of(path),
        decompressed_sha256=decompressed_sha256(path) if path.suffix == ".xz" else None,
    )


def write_document(path: Path, document: Dict[str, Any]) -> None:
    """Never a half-written document: write aside, then replace."""
    temporary = path.with_suffix(".json.tmp")
    with open(temporary, "w", encoding="utf-8") as f:
        json.dump(document, f, ensure_ascii=False, indent=2)
    os.replace(temporary, path)
