"""Privacy-safe, offline report exporters (TXT, CSV, Markdown, HTML) for ZipFreni."""
from __future__ import annotations

from collections.abc import Iterable
import csv
from datetime import datetime, timezone
import html
from pathlib import Path, PurePosixPath

from i18n import level_label, normalize_lang, tr
from scanner import Entry


def format_size(num_bytes: int, lang: str = "tr") -> str:
    """Format byte counts into readable units (B, KB, MB, GB)."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    value = float(num_bytes)
    decimal_sep = "," if normalize_lang(lang) == "tr" else "."
    for unit in ("KB", "MB", "GB", "TB"):
        value /= 1024.0
        if value < 1024.0 or unit == "TB":
            formatted = f"{value:.1f} {unit}"
            return formatted.replace(".", decimal_sep)
    return f"{num_bytes} B"


def _selected_entries(entries: list[Entry], indices: Iterable[int]) -> list[Entry]:
    return [entries[i] for i in sorted(set(indices)) if 0 <= i < len(entries)]


def _safe_basename(archive_name: str | Path | None) -> str:
    """Strip any local directory components (POSIX or Windows) to prevent leaking personal paths."""
    if not archive_name:
        return "-"
    normalized = str(archive_name).replace("\\", "/")
    return PurePosixPath(normalized).name or "-"


def build_text_report(
    entries: list[Entry],
    indices: Iterable[int],
    *,
    include_details: bool = False,
    lang: str = "tr",
) -> str:
    """Build plain-text review list for clipboard copy or .txt export."""
    lines: list[str] = []
    for entry in _selected_entries(entries, indices):
        if include_details:
            reason_str = "; ".join(entry.reasons) if entry.reasons else "-"
            lines.append(
                f"[{level_label(entry.level, lang)}] {entry.name} "
                f"({format_size(entry.size, lang)}) — {reason_str}"
            )
        else:
            lines.append(entry.name)
    return "\n".join(lines)


def _escape_md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def build_markdown_report(
    entries: list[Entry],
    indices: Iterable[int],
    *,
    archive_name: str | Path | None = None,
    profile_name: str = "general",
    lang: str = "tr",
    all_entries_mode: bool = False,
    timestamp_utc: str | None = None,
) -> str:
    """Build a shareable Markdown inspection summary (zero local path leakage)."""
    code = normalize_lang(lang)
    chosen = _selected_entries(entries, indices)
    ts = timestamp_utc or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    high_n = sum(e.level == "high" for e in entries)
    review_n = sum(e.level == "review" for e in entries)
    clean_n = len(entries) - high_n - review_n
    ignored_n = sum(e.ignored for e in entries)
    scope_label = tr("report_mode_all" if all_entries_mode else "report_mode_selected", code)

    lines = [
        f"# {tr('report_title', code)}",
        "",
        f"- **{tr('report_archive', code)}:** `{_safe_basename(archive_name)}`",
        f"- **{tr('report_profile', code)}:** `{profile_name}`",
        f"- **{tr('report_date', code)}:** {ts}",
        f"- **{tr('report_mode', code)}:** {scope_label}",
        "",
        f"| {tr('report_total', code)} | {tr('report_high', code)} | {tr('report_review', code)} | {tr('report_clean', code)} | {tr('report_ignored', code)} |",
        "| ---: | ---: | ---: | ---: | ---: |",
        f"| {len(entries)} | {high_n} | {review_n} | {clean_n} | {ignored_n} |",
        "",
    ]

    if not chosen:
        lines.append(f"*{tr('report_no_entries', code)}*")
    else:
        lines.extend([
            f"| {tr('col_level', code)} | {tr('col_name', code)} | {tr('col_size', code)} | {tr('col_reason', code)} |",
            "| :--- | :--- | ---: | :--- |",
        ])
        for entry in chosen:
            badge = level_label(entry.level, code)
            reason = "; ".join(entry.reasons) if entry.reasons else "-"
            lines.append(
                f"| {_escape_md_cell(badge)} | `{_escape_md_cell(entry.name)}` | "
                f"{format_size(entry.size, code)} | {_escape_md_cell(reason)} |"
            )

    lines.extend(["", "---", "", f"_{tr('report_footer_note', code)}_", ""])
    return "\n".join(lines)


def build_html_report(
    entries: list[Entry],
    indices: Iterable[int],
    *,
    archive_name: str | Path | None = None,
    profile_name: str = "general",
    lang: str = "tr",
    all_entries_mode: bool = False,
    timestamp_utc: str | None = None,
) -> str:
    """Build a self-contained, XSS-safe, offline single-page HTML report."""
    code = normalize_lang(lang)
    chosen = _selected_entries(entries, indices)
    ts = timestamp_utc or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    high_n = sum(e.level == "high" for e in entries)
    review_n = sum(e.level == "review" for e in entries)
    clean_n = len(entries) - high_n - review_n
    ignored_n = sum(e.ignored for e in entries)
    scope_label = tr("report_mode_all" if all_entries_mode else "report_mode_selected", code)

    rows_html: list[str] = []
    for entry in chosen:
        cls = entry.level if entry.level in ("high", "review", "none") else "none"
        reason = "; ".join(entry.reasons) if entry.reasons else "—"
        rows_html.append(
            f"<tr class='row-{cls}'>"
            f"<td><span class='badge badge-{cls}'>{html.escape(level_label(entry.level, code))}</span></td>"
            f"<td class='mono'>{html.escape(entry.name)}</td>"
            f"<td class='num'>{html.escape(format_size(entry.size, code))}</td>"
            f"<td>{html.escape(reason)}</td>"
            f"</tr>"
        )

    table_block = (
        "<table><thead><tr>"
        f"<th>{html.escape(tr('col_level', code))}</th>"
        f"<th>{html.escape(tr('col_name', code))}</th>"
        f"<th class='num'>{html.escape(tr('col_size', code))}</th>"
        f"<th>{html.escape(tr('col_reason', code))}</th>"
        "</tr></thead><tbody>"
        + "".join(rows_html)
        + "</tbody></table>"
        if rows_html
        else f"<p class='empty'>{html.escape(tr('report_no_entries', code))}</p>"
    )

    return f"""<!DOCTYPE html>
<html lang="{code}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(tr('report_title', code))}</title>
<style>
  :root {{ --bg:#f4f6f9; --card:#ffffff; --text:#1e293b; --muted:#64748b; --border:#e2e8f0;
          --high-fg:#b42318; --high-bg:#fff1ef; --rev-fg:#8a5100; --rev-bg:#fff8e6; --ok-fg:#166534; --ok-bg:#ecfdf3; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; padding:28px 18px; background:var(--bg); color:var(--text);
          font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; line-height:1.5; }}
  .wrap {{ max-width:980px; margin:0 auto; background:var(--card); border:1px solid var(--border);
           border-radius:12px; padding:28px; box-shadow:0 4px 18px rgba(15,23,42,.05); }}
  h1 {{ margin:0 0 6px; font-size:24px; }}
  .meta {{ color:var(--muted); font-size:14px; margin-bottom:20px; display:flex; flex-wrap:wrap; gap:16px; }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:12px; margin-bottom:22px; }}
  .card {{ border:1px solid var(--border); border-radius:10px; padding:12px 14px; background:#fafbfd; }}
  .card .k {{ font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.03em; }}
  .card .v {{ font-size:22px; font-weight:700; margin-top:2px; }}
  .card.high .v {{ color:var(--high-fg); }}
  .card.review .v {{ color:var(--rev-fg); }}
  .card.clean .v {{ color:var(--ok-fg); }}
  table {{ width:100%; border-collapse:collapse; font-size:14px; }}
  th, td {{ text-align:left; padding:10px 12px; border-bottom:1px solid var(--border); vertical-align:top; }}
  th {{ background:#f8fafc; font-weight:600; color:#334155; }}
  .num {{ text-align:right; white-space:nowrap; }}
  .mono {{ font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; word-break:break-all; }}
  tr.row-high {{ background:var(--high-bg); }}
  tr.row-review {{ background:var(--rev-bg); }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:12px; font-weight:600; white-space:nowrap; }}
  .badge-high {{ background:#fee4e2; color:var(--high-fg); }}
  .badge-review {{ background:#fef0c7; color:var(--rev-fg); }}
  .badge-none {{ background:var(--ok-bg); color:var(--ok-fg); }}
  .empty {{ color:var(--muted); font-style:italic; }}
  footer {{ margin-top:22px; padding-top:14px; border-top:1px solid var(--border); font-size:12px; color:var(--muted); }}
</style>
</head>
<body>
<div class="wrap">
  <h1>{html.escape(tr('report_title', code))}</h1>
  <div class="meta">
    <span><strong>{html.escape(tr('report_archive', code))}:</strong> {html.escape(_safe_basename(archive_name))}</span>
    <span><strong>{html.escape(tr('report_profile', code))}:</strong> {html.escape(profile_name)}</span>
    <span><strong>{html.escape(tr('report_date', code))}:</strong> {html.escape(ts)}</span>
    <span><strong>{html.escape(tr('report_mode', code))}:</strong> {html.escape(scope_label)}</span>
  </div>
  <div class="cards">
    <div class="card"><div class="k">{html.escape(tr('report_total', code))}</div><div class="v">{len(entries)}</div></div>
    <div class="card high"><div class="k">{html.escape(tr('report_high', code))}</div><div class="v">{high_n}</div></div>
    <div class="card review"><div class="k">{html.escape(tr('report_review', code))}</div><div class="v">{review_n}</div></div>
    <div class="card clean"><div class="k">{html.escape(tr('report_clean', code))}</div><div class="v">{clean_n}</div></div>
    <div class="card"><div class="k">{html.escape(tr('report_ignored', code))}</div><div class="v">{ignored_n}</div></div>
  </div>
  {table_block}
  <footer>{html.escape(tr('report_footer_note', code))}</footer>
</div>
</body>
</html>
"""


def write_report(
    target_path: str | Path,
    entries: list[Entry],
    checked_indices: Iterable[int],
    *,
    archive_name: str | Path | None = None,
    profile_name: str = "general",
    lang: str = "tr",
    all_entries_mode: bool = False,
) -> None:
    """Write selected or full entries to .html, .md, .csv, or .txt report."""
    path = Path(target_path)
    ext = path.suffix.lower()
    code = normalize_lang(lang)

    if ext == ".csv":
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                tr("col_name", code),
                "Boyut (Bayt)" if code == "tr" else "Size (Bytes)",
                tr("col_level", code),
                tr("col_reason", code),
            ])
            for entry in _selected_entries(entries, checked_indices):
                writer.writerow(
                    [entry.name, entry.size, level_label(entry.level, code), "; ".join(entry.reasons)]
                )
    elif ext in (".md", ".markdown"):
        content = build_markdown_report(
            entries,
            checked_indices,
            archive_name=archive_name,
            profile_name=profile_name,
            lang=code,
            all_entries_mode=all_entries_mode,
        )
        path.write_text(content, encoding="utf-8")
    elif ext in (".html", ".htm"):
        content = build_html_report(
            entries,
            checked_indices,
            archive_name=archive_name,
            profile_name=profile_name,
            lang=code,
            all_entries_mode=all_entries_mode,
        )
        path.write_text(content, encoding="utf-8")
    else:
        content = build_text_report(entries, checked_indices, include_details=True, lang=code)
        path.write_text(content + "\n", encoding="utf-8")
