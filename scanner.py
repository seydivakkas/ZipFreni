"""Read ZIP/TAR archive metadata only; never extract files to disk."""
from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
import fnmatch
import io
import json
from pathlib import Path, PurePosixPath
import sys
import tarfile
import unicodedata
import zipfile

from i18n import BUILTIN_PROFILE_LABELS, normalize_lang, scanner_msg, tr

MAX_ARCHIVE_BYTES = 256 * 1024 * 1024
MAX_ENTRIES = 20_000
MAX_NESTED_ZIP_DEPTH = 3
MAX_NESTED_ZIP_BYTES = 32 * 1024 * 1024
SUSPICIOUS_UNCOMPRESSED_BYTES = 100 * 1024 * 1024
SUSPICIOUS_COMPRESSION_RATIO = 100
IGNORE_FILENAME = ".zipfreniignore"

SUPPORTED_TAR_SUFFIXES: tuple[str, ...] = (
    ".tar",
    ".tar.gz",
    ".tgz",
    ".tar.bz2",
    ".tbz2",
    ".tar.xz",
    ".txz",
)


def resolve_rules_path() -> Path:
    """Resolve rules.json both in source checkouts and PyInstaller bundles."""
    if getattr(sys, "frozen", False):
        exe_adjacent = Path(sys.executable).with_name("rules.json")
        if exe_adjacent.is_file():
            return exe_adjacent
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass) / "rules.json"
    return Path(__file__).with_name("rules.json")


RULES_PATH = resolve_rules_path()


class ScanError(ValueError):
    """Raised when an archive or rule configuration cannot be scanned."""


@dataclass(frozen=True)
class Entry:
    """Single non-directory archive member evaluated strictly from metadata."""

    name: str
    size: int
    level: str
    reasons: tuple[str, ...]
    ignored: bool = False


@dataclass(frozen=True)
class ProfileConfig:
    """Normalized representation of a profile from rules.json."""

    key: str
    rules: list[dict[str, str]]
    allowed_extensions: tuple[str, ...] = ()
    disallowed_level: str = "review"
    label_tr: str | None = None
    label_en: str | None = None


def normalize(text: str) -> str:
    """Normalize text for Turkish-aware, case-insensitive path matching."""
    return (
        unicodedata.normalize("NFKC", text)
        .casefold()
        .replace("i\u0307", "i")
        .replace("ı", "i")
        .replace("\\", "/")
    )


def _normalize_ext(ext: str) -> str:
    cleaned = normalize(ext.strip())
    if not cleaned:
        return ""
    return cleaned if cleaned.startswith(".") else f".{cleaned}"


def _entry_extensions(norm_path: str) -> tuple[str, ...]:
    """Return candidate lowercase extensions (including compound like .tar.gz)."""
    name = PurePosixPath(norm_path).name
    suffixes = PurePosixPath(name).suffixes
    if not suffixes:
        return ()
    candidates = [suffixes[-1]]
    if len(suffixes) >= 2:
        candidates.append("".join(suffixes[-2:]))
    return tuple(candidates)


def _validate_rule_list(rules: object) -> None:
    if not isinstance(rules, list):
        raise ScanError("Kural listesi geçersiz.")
    for rule in rules:
        if (
            not isinstance(rule, dict)
            or rule.get("level") not in ("high", "review")
            or not all(isinstance(rule.get(k), str) and rule[k].strip() for k in ("pattern", "reason"))
        ):
            raise ScanError("Kural biçimi geçersiz.")
        reason_en = rule.get("reason_en")
        if reason_en is not None and (not isinstance(reason_en, str) or not reason_en.strip()):
            raise ScanError("İngilizce kural açıklaması geçersiz.")


def validate_rules_data(data: object) -> dict[str, object]:
    """Validate rules.json structure (supports both list and dict profile configs)."""
    if not isinstance(data, dict) or "general" not in data:
        raise ScanError("Kural dosyası geçersiz.")
    for profile, spec in data.items():
        if not isinstance(profile, str) or not profile.strip():
            raise ScanError("Kural profili geçersiz.")
        if isinstance(spec, list):
            _validate_rule_list(spec)
        elif isinstance(spec, dict):
            rules = spec.get("rules", [])
            _validate_rule_list(rules)
            allowed = spec.get("allowed_extensions", [])
            if not isinstance(allowed, list) or not all(
                isinstance(x, str) and x.strip() for x in allowed
            ):
                raise ScanError("İzin verilen uzantı listesi geçersiz.")
            disallowed_level = spec.get("disallowed_level", "review")
            if disallowed_level not in ("high", "review"):
                raise ScanError("Uzantı politikası düzeyi geçersiz.")
            for label_key in ("label_tr", "label_en"):
                label_val = spec.get(label_key)
                if label_val is not None and (not isinstance(label_val, str) or not label_val.strip()):
                    raise ScanError("Profil etiketi geçersiz.")
        else:
            raise ScanError("Kural profili geçersiz.")
    return data


def load_rules(path: str | Path = RULES_PATH) -> dict[str, object]:
    """Load and validate rule profiles from a JSON configuration file."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return validate_rules_data(data)


def save_rules(data: dict[str, object], path: str | Path = RULES_PATH) -> None:
    """Validate and atomically save rules.json."""
    validated = validate_rules_data(data)
    target = Path(path)
    tmp_path = target.with_suffix(target.suffix + ".tmp")
    tmp_path.write_text(json.dumps(validated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(target)


def get_profile_config(rules_data: dict[str, object], profile: str) -> ProfileConfig:
    """Extract normalized ProfileConfig for a given profile key."""
    if profile not in rules_data:
        raise ScanError(f"Bilinmeyen teslim profili: {profile}")
    spec = rules_data[profile]
    if isinstance(spec, list):
        return ProfileConfig(key=profile, rules=list(spec))
    assert isinstance(spec, dict)
    allowed = tuple(
        dict.fromkeys(_normalize_ext(x) for x in spec.get("allowed_extensions", []) if _normalize_ext(x))
    )
    return ProfileConfig(
        key=profile,
        rules=list(spec.get("rules", [])),
        allowed_extensions=allowed,
        disallowed_level=str(spec.get("disallowed_level", "review")),
        label_tr=spec.get("label_tr"),
        label_en=spec.get("label_en"),
    )


def profile_label(profile_key: str, rules_data: dict[str, object] | None = None, lang: str = "tr") -> str:
    """Return localized display name for a profile key."""
    code = normalize_lang(lang)
    if rules_data and profile_key in rules_data and isinstance(rules_data[profile_key], dict):
        spec = rules_data[profile_key]
        custom = spec.get(f"label_{code}") or spec.get("label_tr") or spec.get("label_en")
        if isinstance(custom, str) and custom.strip():
            return custom.strip()
    builtin = BUILTIN_PROFILE_LABELS.get(code, BUILTIN_PROFILE_LABELS["tr"])
    return builtin.get(profile_key, profile_key.replace("_", " ").capitalize())


def list_profiles(rules_path: str | Path = RULES_PATH) -> list[str]:
    """Return available profile keys from rules.json, starting with 'general'."""
    try:
        rules = load_rules(rules_path)
    except ScanError:
        raise
    except (OSError, ValueError, TypeError, UnicodeError) as exc:
        raise ScanError(f"Kural dosyası okunamadı: {exc}") from exc
    keys = [k for k in rules if k != "general"]
    return ["general", *keys]


def parse_ignore_text(text: str) -> list[str]:
    """Parse .zipfreniignore lines into normalized non-empty glob patterns."""
    patterns: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        patterns.append(line)
    return patterns


def load_ignore_patterns(path: str | Path) -> list[str]:
    """Load ignore/allowlist glob patterns from a .zipfreniignore file."""
    try:
        content = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ScanError(f"İzin listesi okunamadı: {exc}") from exc
    return parse_ignore_text(content)


def discover_ignore_file(archive_path: str | Path) -> Path | None:
    """Return a sibling .zipfreniignore file next to the archive, if present."""
    candidate = Path(archive_path).resolve().parent / IGNORE_FILENAME
    return candidate if candidate.is_file() else None


def _prepare_rules(rules: list[dict[str, str]], lang: str = "tr") -> list[tuple[str, str, str]]:
    """Pre-normalize rule patterns once per scan with localized reason text."""
    code = normalize_lang(lang)
    prepared: list[tuple[str, str, str]] = []
    for r in rules:
        reason = r.get("reason_en") if code == "en" and r.get("reason_en") else r["reason"]
        prepared.append((normalize(r["pattern"]), r["level"], reason))
    return prepared


def _prepare_ignore_patterns(patterns: Sequence[str] | None) -> list[str]:
    if not patterns:
        return []
    return [normalize(p) for p in patterns if p and p.strip()]


def _has_control_chars(text: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in text)


def _canonical_relpath(text: str) -> str:
    """Canonicalize relative paths for duplicate detection (e.g. './a//b' -> 'a/b')."""
    parts = [p for p in normalize(text).split("/") if p and p != "."]
    return "/".join(parts)


def _matches_any(candidates: tuple[str, ...], patterns: Sequence[str]) -> bool:
    return any(fnmatch.fnmatchcase(part, pat) for pat in patterns for part in candidates)


def _is_suspicious_ratio(size: int, compress_size: int | None) -> bool:
    return (
        compress_size is not None
        and size >= SUSPICIOUS_UNCOMPRESSED_BYTES
        and (compress_size == 0 or (size / compress_size) >= SUSPICIOUS_COMPRESSION_RATIO)
    )


def classify(
    name: str,
    size: int,
    flags: int,
    rules: list[dict[str, str]] | list[tuple[str, str, str]],
    compress_size: int | None = None,
    is_duplicate: bool = False,
    *,
    lang: str = "tr",
    allowed_extensions: Sequence[str] = (),
    disallowed_level: str = "review",
    ignore_patterns: Sequence[str] = (),
    extra_hits: Sequence[tuple[str, str]] = (),
    skip_nested_archive_rule: bool = False,
) -> Entry:
    """Classify a single archive member using only its metadata and active rules."""
    code = normalize_lang(lang)
    # For nested paths like "outer.zip::inner/file.env", evaluate the inner path as well as full path
    inner_name = name.split("::")[-1] if "::" in name else name
    path = normalize(inner_name)
    full_path = normalize(name)
    parts = [p for p in path.split("/") if p]
    canonical = _canonical_relpath(inner_name)

    security_hits: list[tuple[str, str]] = []
    regular_hits: list[tuple[str, str]] = []

    if (
        path.startswith("/")
        or (len(path) >= 2 and path[1] == ":")
        or ".." in parts
        or _has_control_chars(inner_name)
    ):
        security_hits.append(("high", scanner_msg("path_anomaly", code)))

    for level, reason in extra_hits:
        if level == "high":
            security_hits.append((level, reason))
        else:
            regular_hits.append((level, reason))

    if flags & 1:
        regular_hits.append(("review", scanner_msg("encrypted", code)))

    if _is_suspicious_ratio(size, compress_size):
        regular_hits.append(("review", scanner_msg("suspicious_ratio", code)))

    if is_duplicate:
        regular_hits.append(("review", scanner_msg("duplicate_path", code)))

    if allowed_extensions:
        norm_allowed = {_normalize_ext(ext) for ext in allowed_extensions if _normalize_ext(ext)}
        entry_exts = _entry_extensions(path)
        if not any(ext in norm_allowed for ext in entry_exts):
            regular_hits.append((disallowed_level, scanner_msg("disallowed_ext", code)))

    candidates = (path, *parts)
    for rule in rules:
        if isinstance(rule, tuple):
            pattern, rule_level, rule_reason = rule
        else:
            pattern = normalize(rule["pattern"])
            rule_level = rule["level"]
            rule_reason = (
                rule.get("reason_en")
                if code == "en" and rule.get("reason_en")
                else rule["reason"]
            )
        if skip_nested_archive_rule and pattern == "*.zip":
            continue
        if any(fnmatch.fnmatchcase(part, pattern) for part in candidates):
            regular_hits.append((rule_level, rule_reason))

    # .zipfreniignore suppresses non-critical/rule hits, never path-traversal/symlink security hits
    prep_ignore = _prepare_ignore_patterns(ignore_patterns)
    ignore_candidates = (full_path, path, canonical, *parts)
    is_ignored = False
    if prep_ignore and not security_hits and regular_hits and _matches_any(ignore_candidates, prep_ignore):
        regular_hits = []
        is_ignored = True

    hits = [*security_hits, *regular_hits]
    level = "high" if any(h[0] == "high" for h in hits) else "review" if hits else "none"
    reasons = tuple(dict.fromkeys(h[1] for h in hits))
    return Entry(name, size, level, reasons, ignored=is_ignored)


def _is_directory_entry(info: zipfile.ZipInfo) -> bool:
    """Return True for standard POSIX or Windows empty directory entries."""
    if info.is_dir():
        return True
    return info.orig_filename.endswith("\\") and info.file_size == 0


def _is_tar_path(path: Path) -> bool:
    lower = path.name.lower()
    return any(lower.endswith(suffix) for suffix in SUPPORTED_TAR_SUFFIXES)


def _scan_zip_object(
    archive: zipfile.ZipFile,
    active_rules: list[tuple[str, str, str]],
    *,
    lang: str,
    allowed_extensions: tuple[str, ...],
    disallowed_level: str,
    ignore_patterns: list[str],
    nested_zip_depth: int,
    current_depth: int,
    prefix: str,
    entry_budget: list[int],
) -> list[Entry]:
    infos = archive.infolist()
    entry_budget[0] += len(infos)
    if entry_budget[0] > MAX_ENTRIES:
        raise ScanError("Arşiv kayıt sayısı sınırı aşıldı (20.000).")

    file_infos = [info for info in infos if not _is_directory_entry(info)]
    seen_counts: dict[str, int] = {}
    for info in file_infos:
        norm = _canonical_relpath(info.orig_filename)
        seen_counts[norm] = seen_counts.get(norm, 0) + 1

    results: list[Entry] = []
    for info in file_infos:
        norm = _canonical_relpath(info.orig_filename)
        display_name = f"{prefix}{info.orig_filename}"
        is_nested_zip = normalize(info.orig_filename).endswith(".zip")
        nested_entries: list[Entry] = []
        extra_hits: list[tuple[str, str]] = []
        inspected_nested = False

        if is_nested_zip and nested_zip_depth > 0:
            if info.flag_bits & 1:
                extra_hits.append(("review", scanner_msg("nested_zip_skipped_encrypted", lang)))
            elif info.file_size > MAX_NESTED_ZIP_BYTES:
                extra_hits.append(("review", scanner_msg("nested_zip_skipped_large", lang)))
            elif _is_suspicious_ratio(info.file_size, info.compress_size):
                pass  # suspicious ratio already flagged by classify()
            elif current_depth >= nested_zip_depth:
                extra_hits.append(("review", scanner_msg("nested_zip_skipped_depth", lang)))
            else:
                try:
                    with archive.open(info, "r") as nested_stream:
                        raw_bytes = nested_stream.read(MAX_NESTED_ZIP_BYTES + 1)
                    if len(raw_bytes) > MAX_NESTED_ZIP_BYTES:
                        extra_hits.append(("review", scanner_msg("nested_zip_skipped_large", lang)))
                    else:
                        with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as child_zip:
                            nested_entries = _scan_zip_object(
                                child_zip,
                                active_rules,
                                lang=lang,
                                allowed_extensions=allowed_extensions,
                                disallowed_level=disallowed_level,
                                ignore_patterns=ignore_patterns,
                                nested_zip_depth=nested_zip_depth,
                                current_depth=current_depth + 1,
                                prefix=f"{display_name}::",
                                entry_budget=entry_budget,
                            )
                            inspected_nested = True
                except ScanError:
                    raise
                except (
                    OSError,
                    ValueError,
                    RuntimeError,
                    zipfile.BadZipFile,
                    NotImplementedError,
                    UnicodeError,
                ):
                    extra_hits.append(("review", scanner_msg("nested_zip_unreadable", lang)))

        results.append(
            classify(
                display_name,
                info.file_size,
                info.flag_bits,
                active_rules,
                compress_size=info.compress_size,
                is_duplicate=seen_counts[norm] > 1,
                lang=lang,
                allowed_extensions=allowed_extensions,
                disallowed_level=disallowed_level,
                ignore_patterns=ignore_patterns,
                extra_hits=extra_hits,
                skip_nested_archive_rule=inspected_nested,
            )
        )
        results.extend(nested_entries)

    return results


def _scan_tar_stream(
    file_obj,
    active_rules: list[tuple[str, str, str]],
    *,
    lang: str,
    allowed_extensions: tuple[str, ...],
    disallowed_level: str,
    ignore_patterns: list[str],
) -> list[Entry]:
    with tarfile.open(fileobj=file_obj, mode="r:*") as tf:
        members = tf.getmembers()
        if len(members) > MAX_ENTRIES:
            raise ScanError("Arşiv kayıt sayısı sınırı aşıldı (20.000).")

        file_members = [m for m in members if not m.isdir()]
        seen_counts: dict[str, int] = {}
        for m in file_members:
            norm = _canonical_relpath(m.name)
            seen_counts[norm] = seen_counts.get(norm, 0) + 1

        results: list[Entry] = []
        for m in file_members:
            norm = _canonical_relpath(m.name)
            extra_hits: list[tuple[str, str]] = []
            if m.issym() or m.islnk():
                extra_hits.append(("high", scanner_msg("symlink_entry", lang)))
            elif m.isdev() or m.isfifo():
                extra_hits.append(("high", scanner_msg("special_device", lang)))
            results.append(
                classify(
                    m.name,
                    max(0, int(m.size)),
                    0,
                    active_rules,
                    compress_size=None,
                    is_duplicate=seen_counts[norm] > 1,
                    lang=lang,
                    allowed_extensions=allowed_extensions,
                    disallowed_level=disallowed_level,
                    ignore_patterns=ignore_patterns,
                    extra_hits=extra_hits,
                )
            )
        return results


def scan_archive(
    path: str | Path,
    profile: str = "general",
    rules_path: str | Path = RULES_PATH,
    *,
    lang: str = "tr",
    ignore_patterns: Sequence[str] | None = None,
    ignore_file: str | Path | None = None,
    auto_ignore: bool = False,
    nested_zip_depth: int = 0,
) -> list[Entry]:
    """Inspect a ZIP or TAR archive's metadata without extracting files to disk."""
    archive_path = Path(path)
    code = normalize_lang(lang)
    clamped_depth = max(0, min(int(nested_zip_depth), MAX_NESTED_ZIP_DEPTH))

    try:
        rules_data = load_rules(rules_path)
        general_cfg = get_profile_config(rules_data, "general")
        profile_cfg = get_profile_config(rules_data, profile)
        active_raw = general_cfg.rules + (profile_cfg.rules if profile != "general" else [])
        active = _prepare_rules(active_raw, lang=code)

        merged_ignore: list[str] = []
        if auto_ignore and ignore_file is None:
            discovered = discover_ignore_file(archive_path)
            if discovered is not None:
                merged_ignore.extend(load_ignore_patterns(discovered))
        if ignore_file is not None:
            merged_ignore.extend(load_ignore_patterns(ignore_file))
        if ignore_patterns:
            merged_ignore.extend(p for p in ignore_patterns if p and p.strip())

        with open(archive_path, "rb") as f:
            f.seek(0, 2)
            if f.tell() > MAX_ARCHIVE_BYTES:
                raise ScanError("Arşiv 256 MiB sınırını aşıyor.")
            f.seek(0)
            magic = f.read(4)
            f.seek(0)

            is_zip_magic = magic in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
            if is_zip_magic or (not _is_tar_path(archive_path) and zipfile.is_zipfile(f)):
                f.seek(0)
                with zipfile.ZipFile(f, "r") as archive:
                    return _scan_zip_object(
                        archive,
                        active,
                        lang=code,
                        allowed_extensions=profile_cfg.allowed_extensions,
                        disallowed_level=profile_cfg.disallowed_level,
                        ignore_patterns=merged_ignore,
                        nested_zip_depth=clamped_depth,
                        current_depth=0,
                        prefix="",
                        entry_budget=[0],
                    )

            f.seek(0)
            if _is_tar_path(archive_path):
                return _scan_tar_stream(
                    f,
                    active,
                    lang=code,
                    allowed_extensions=profile_cfg.allowed_extensions,
                    disallowed_level=profile_cfg.disallowed_level,
                    ignore_patterns=merged_ignore,
                )

            raise ScanError("Desteklenmeyen veya bozuk arşiv dosyası (yalnızca ZIP ve TAR desteklenir).")
    except ScanError:
        raise
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        zipfile.BadZipFile,
        tarfile.TarError,
        NotImplementedError,
        UnicodeError,
    ) as exc:
        raise ScanError(f"Arşiv veya kural dosyası okunamadı: {exc}") from exc


def scan_zip(
    path: str | Path,
    profile: str = "general",
    rules_path: str | Path = RULES_PATH,
    *,
    lang: str = "tr",
    ignore_patterns: Sequence[str] | None = None,
    ignore_file: str | Path | None = None,
    auto_ignore: bool = False,
    nested_zip_depth: int = 0,
) -> list[Entry]:
    """Backward-compatible wrapper around scan_archive()."""
    return scan_archive(
        path,
        profile=profile,
        rules_path=rules_path,
        lang=lang,
        ignore_patterns=ignore_patterns,
        ignore_file=ignore_file,
        auto_ignore=auto_ignore,
        nested_zip_depth=nested_zip_depth,
    )


def _build_cli_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scanner.py",
        description="ZipFreni CLI — ZIP ve TAR arşivlerini salt okunur olarak üst veri üzerinden tarar.",
    )
    parser.add_argument("archive", help="Taranacak ZIP veya TAR dosyasının yolu")
    parser.add_argument(
        "-p",
        "--profile",
        default="general",
        help="Teslim profili (varsayılan: general; örn. architecture, software, pdf_and_images)",
    )
    parser.add_argument(
        "--rules",
        default=str(RULES_PATH),
        help="Özel rules.json dosyasının yolu",
    )
    parser.add_argument(
        "--lang",
        choices=("tr", "en"),
        default="tr",
        help="Çıktı dili (tr veya en; varsayılan: tr)",
    )
    parser.add_argument(
        "--ignore",
        dest="ignore_file",
        default=None,
        help="Özel .zipfreniignore izin listesi dosyasının yolu",
    )
    parser.add_argument(
        "--no-ignore",
        action="store_true",
        help="Arşiv yanındaki .zipfreniignore dosyasının otomatik okunmasını devre dışı bırak",
    )
    parser.add_argument(
        "--nested-depth",
        type=int,
        default=0,
        help=f"İç içe ZIP üst veri tarama derinliği (0-{MAX_NESTED_ZIP_DEPTH}; varsayılan: 0 = kapalı)",
    )
    parser.add_argument(
        "--only-risk",
        action="store_true",
        help="Yalnızca uyarı içeren dosyaları listele",
    )
    parser.add_argument(
        "--fail-on",
        choices=("any", "high"),
        default="any",
        help="Çıkış kodu 1 tetikleme düzeyi (any: kritik+incele, high: yalnızca kritik)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Sonucu JSON biçiminde yazdır",
    )
    parser.add_argument(
        "--report-md",
        default=None,
        help="Özet raporu Markdown (.md) dosyasına yaz",
    )
    parser.add_argument(
        "--report-html",
        default=None,
        help="Özet raporu tek sayfalık HTML (.html) dosyasına yaz",
    )
    return parser


def _configure_stdio_utf8() -> None:
    """Ensure UTF-8 output on Windows consoles using legacy code pages (e.g. cp1252)."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def main(argv: list[str] | None = None) -> int:
    """Run ZipFreni in headless CLI mode.

    Exit codes:
      0: Archive scanned cleanly with no triggering warnings.
      1: Triggering warnings found (controlled by --fail-on).
      2: Scan error (invalid archive, missing file, or invalid rules).
    """
    _configure_stdio_utf8()
    parser = _build_cli_parser()
    args = parser.parse_args(argv)
    lang = normalize_lang(args.lang)

    try:
        entries = scan_archive(
            args.archive,
            profile=args.profile,
            rules_path=args.rules,
            lang=lang,
            ignore_file=args.ignore_file,
            auto_ignore=not args.no_ignore,
            nested_zip_depth=args.nested_depth,
        )
    except ScanError as exc:
        if args.as_json:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        else:
            prefix = "Error" if lang == "en" else "Hata"
            print(f"{prefix}: {exc}", file=sys.stderr)
        return 2

    # Privacy: expose only the archive filename (basename), never full local directory paths
    archive_display = Path(args.archive).name
    high_n = sum(e.level == "high" for e in entries)
    review_n = sum(e.level == "review" for e in entries)
    clean_n = len(entries) - high_n - review_n
    ignored_n = sum(e.ignored for e in entries)
    flagged = [e for e in entries if e.level != "none"]
    visible = flagged if args.only_risk else entries

    if args.report_md or args.report_html:
        from reporting import write_report

        indices = set(range(len(entries))) if not args.only_risk else {
            i for i, e in enumerate(entries) if e.level != "none"
        }
        try:
            if args.report_md:
                write_report(
                    args.report_md,
                    entries,
                    indices,
                    archive_name=archive_display,
                    profile_name=args.profile,
                    lang=lang,
                    all_entries_mode=not args.only_risk,
                )
            if args.report_html:
                write_report(
                    args.report_html,
                    entries,
                    indices,
                    archive_name=archive_display,
                    profile_name=args.profile,
                    lang=lang,
                    all_entries_mode=not args.only_risk,
                )
        except OSError as exc:
            print(f"Report write error: {exc}", file=sys.stderr)
            return 2

    if args.as_json:
        payload = {
            "archive": archive_display,
            "profile": args.profile,
            "lang": lang,
            "total": len(entries),
            "high": high_n,
            "review": review_n,
            "clean": clean_n,
            "ignored": ignored_n,
            "entries": [
                {
                    "name": e.name,
                    "size": e.size,
                    "level": e.level,
                    "reasons": list(e.reasons),
                    "ignored": e.ignored,
                }
                for e in visible
            ],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        hdr_archive = tr("report_archive", lang)
        hdr_profile = tr("report_profile", lang)
        summary_str = tr(
            "summary_line",
            lang,
            total=len(entries),
            high=high_n,
            review=review_n,
            clean=clean_n,
        )
        if ignored_n:
            summary_str += tr("summary_ignored_suffix", lang, ignored=ignored_n)
        print(f"{hdr_archive}: {archive_display} | {hdr_profile}: {args.profile}")
        print(summary_str)
        level_labels = {
            "high": tr("cli_level_high", lang),
            "review": tr("cli_level_review", lang),
            "none": tr("cli_level_none", lang),
        }
        for entry in visible:
            reason_str = f" — {'; '.join(entry.reasons)}" if entry.reasons else ""
            print(f"  [{level_labels[entry.level]}] {entry.name} ({entry.size} B){reason_str}")

    if args.fail_on == "high":
        return 1 if high_n > 0 else 0
    return 1 if flagged else 0


if __name__ == "__main__":
    raise SystemExit(main())
