"""Build a portable single-file ZipFreni executable using PyInstaller."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def build_executable(name: str = "ZipFreni") -> Path:
    sep = ";" if os.name == "nt" else ":"
    rules_arg = f"{ROOT / 'rules.json'}{sep}."
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        name,
        "--add-data",
        rules_arg,
        str(ROOT / "main.py"),
    ]
    subprocess.run(cmd, cwd=ROOT, check=True)
    suffix = ".exe" if os.name == "nt" else ""
    artifact = ROOT / "dist" / f"{name}{suffix}"
    if not artifact.is_file():
        raise FileNotFoundError(f"Expected build artifact not found: {artifact}")
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    sha_file = artifact.with_name(f"{artifact.name}.sha256")
    sha_file.write_text(f"{digest}  {artifact.name}\n", encoding="utf-8")
    print(f"Built: {artifact.name} (SHA-256: {digest})")
    return artifact


if __name__ == "__main__":
    target_name = sys.argv[1] if len(sys.argv) > 1 else "ZipFreni"
    build_executable(target_name)
