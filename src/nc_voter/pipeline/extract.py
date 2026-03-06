"""Download files with progress and extract ZIPs."""

from __future__ import annotations

import zipfile
from pathlib import Path

import httpx
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    TextColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)

from nc_voter.config import RAW_DIR


def head_metadata(url: str) -> dict:
    """HTTP HEAD to get Last-Modified, ETag, and Content-Length."""
    with httpx.Client(follow_redirects=True) as client:
        resp = client.head(url, timeout=30)
        resp.raise_for_status()
    return {
        "last_modified": resp.headers.get("Last-Modified"),
        "etag": resp.headers.get("ETag"),
        "content_length": int(resp.headers["Content-Length"])
        if "Content-Length" in resp.headers
        else None,
    }


def download(url: str, dest: Path, *, label: str = "Downloading") -> Path:
    """Stream-download a URL to dest with a Rich progress bar."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")

    with httpx.Client(follow_redirects=True) as client:
        with client.stream("GET", url, timeout=httpx.Timeout(30, read=300)) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("Content-Length", 0)) or None

            with Progress(
                TextColumn("[bold blue]{task.description}"),
                BarColumn(),
                DownloadColumn(),
                TransferSpeedColumn(),
                TimeRemainingColumn(),
            ) as progress:
                task = progress.add_task(label, total=total)
                with open(tmp, "wb") as f:
                    for chunk in resp.iter_bytes(chunk_size=1024 * 256):
                        f.write(chunk)
                        progress.update(task, advance=len(chunk))

    tmp.rename(dest)
    return dest


def extract_zip(zip_path: Path, dest_dir: Path | None = None) -> Path:
    """Extract a ZIP file and return the extraction directory."""
    dest = dest_dir or zip_path.parent
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(dest)
    return dest


def download_and_extract(url: str, source_name: str) -> Path:
    """Download a ZIP and extract it, returning the raw directory."""
    zip_path = RAW_DIR / f"{source_name}.zip"
    download(url, zip_path, label=source_name)
    extract_zip(zip_path, RAW_DIR)
    return RAW_DIR
