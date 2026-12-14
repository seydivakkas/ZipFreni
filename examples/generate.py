"""Generate deterministic, 100% synthetic demo ZIP and TAR.GZ archives."""
from __future__ import annotations

import io
from pathlib import Path
import tarfile
from zipfile import ZIP_DEFLATED, ZipFile

BASE = Path(__file__).parent
SYNTHETIC_PAYLOAD = "SENTETIK DEMO - gerçek belge veya gizli bilgi değildir.\n"


def generate_examples() -> None:
    zip_sets = {
        "clean_delivery.zip": [
            "onayli-rapor.pdf",
            "cephe-01.png",
            "sunum.jpg",
        ],
        "risky_delivery.zip": [
            "onayli-rapor.pdf",
            "cephe-01.png",
            "sunum.jpg",
            ".env",
            "fiyat-teklifi-eski.xlsx",
            "müşteri-notları.txt",
            "kaynak-cizim.dwg",
            "proje/.git/config",
        ],
    }
    for name, files in zip_sets.items():
        with ZipFile(BASE / name, "w", ZIP_DEFLATED) as z:
            for item in files:
                z.writestr(item, SYNTHETIC_PAYLOAD)

    # Also generate a synthetic .tar.gz example for TAR metadata testing
    tar_path = BASE / "sample_delivery.tar.gz"
    payload_bytes = SYNTHETIC_PAYLOAD.encode("utf-8")
    with tarfile.open(tar_path, "w:gz") as tf:
        for item in ("onayli-rapor.pdf", "cephe-01.png", "sunum.jpg"):
            info = tarfile.TarInfo(name=item)
            info.size = len(payload_bytes)
            info.mtime = 1735689600  # deterministic UTC timestamp (2025-01-01)
            tf.addfile(info, io.BytesIO(payload_bytes))


if __name__ == "__main__":
    generate_examples()
