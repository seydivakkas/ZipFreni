import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from main import (
    build_review_text,
    build_summary_text,
    filter_and_sort_entries,
    format_size,
    profile_display_name,
    write_report,
)
from reporting import build_html_report, build_markdown_report
from scanner import (
    Entry,
    ScanError,
    classify,
    get_profile_config,
    list_profiles,
    load_rules,
    parse_ignore_text,
    save_rules,
    scan_archive,
    scan_zip,
)


class ScannerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Path(self.tmp.name) / "test.zip"

    def make(self, names):
        with zipfile.ZipFile(self.p, "w") as z:
            for name in names:
                z.writestr(name, "synthetic")

    def make_tar(self, filename: str, members: list[tuple[str, bytes, int, str]]) -> Path:
        """Create a tar/tar.gz archive. Each tuple is (name, data, type_const, linkname)."""
        target = Path(self.tmp.name) / filename
        mode = "w:gz" if filename.endswith((".tar.gz", ".tgz")) else "w"
        with tarfile.open(target, mode) as tf:
            for name, data, kind, linkname in members:
                info = tarfile.TarInfo(name=name)
                info.type = kind
                if linkname:
                    info.linkname = linkname
                if kind == tarfile.REGTYPE:
                    info.size = len(data)
                    tf.addfile(info, io.BytesIO(data))
                else:
                    tf.addfile(info)
        return target

    def test_rules_and_no_member_reads(self):
        self.make([
            "nested/.ENV",
            ".git/config",
            "MÜŞTERİ-notu.txt",
            "render.jpg",
            "backup.zip",
            "source.DWG",
        ])
        before = hashlib.sha256(self.p.read_bytes()).digest()
        with (
            patch.object(zipfile.ZipFile, "open", side_effect=AssertionError("member read")),
            patch.object(zipfile.ZipFile, "extract", side_effect=AssertionError("extract")),
        ):
            records = scan_zip(self.p, "architecture")
        self.assertEqual([r.level for r in records], ["high", "high", "review", "none", "review", "review"])
        self.assertEqual(before, hashlib.sha256(self.p.read_bytes()).digest())

    def test_profile(self):
        self.make(["source.dwg", "node_modules/pkg/index.js"])
        self.assertEqual([r.level for r in scan_zip(self.p, "general")], ["none", "none"])
        self.assertEqual([r.level for r in scan_zip(self.p, "architecture")], ["review", "none"])
        self.assertEqual([r.level for r in scan_zip(self.p, "software")], ["none", "review"])

    def test_list_profiles(self):
        profiles = list_profiles()
        self.assertEqual(profiles[0], "general")
        self.assertIn("architecture", profiles)
        self.assertIn("software", profiles)
        self.assertIn("pdf_and_images", profiles)

    def test_empty_and_dirs(self):
        with zipfile.ZipFile(self.p, "w") as z:
            z.writestr("folder/", "")
            z.writestr("win_folder\\", "")
        self.assertEqual(scan_zip(self.p), [])

    def test_invalid_zip(self):
        self.p.write_text("not zip", encoding="utf-8")
        self.assertRaises(ScanError, scan_zip, self.p)

    def test_unknown_profile(self):
        self.make([])
        self.assertRaises(ScanError, scan_zip, self.p, "unknown")

    def test_entry_limit(self):
        self.make(["one", "two"])
        with patch("scanner.MAX_ENTRIES", 1):
            self.assertRaises(ScanError, scan_zip, self.p)

    def test_file_limit(self):
        self.make(["one"])
        with patch("scanner.MAX_ARCHIVE_BYTES", 1):
            self.assertRaises(ScanError, scan_zip, self.p)

    def test_path_traversal_and_control_chars(self):
        for bad_path in ("../secret.txt", "/etc/passwd", "C:\\Windows\\win.ini", "bad\x00name.txt"):
            entry = classify(bad_path, 10, 0, [])
            self.assertEqual(entry.level, "high")
            self.assertIn("Olağan dışı arşiv içi yol", entry.reasons)

    def test_encrypted_flag_and_suspicious_ratio(self):
        encrypted = classify("report.pdf", 1024, 1, [])
        self.assertEqual(encrypted.level, "review")
        self.assertIn("Şifreli kayıt; içerik incelenmedi", encrypted.reasons)

        bomb_like = classify("huge.bin", 200 * 1024 * 1024, 0, [], compress_size=1024)
        self.assertEqual(bomb_like.level, "review")
        self.assertIn("Olağan dışı sıkıştırma oranı (yüksek açılmış boyut)", bomb_like.reasons)

        zero_comp = classify("zero.bin", 200 * 1024 * 1024, 0, [], compress_size=0)
        self.assertEqual(zero_comp.level, "review")
        self.assertIn("Olağan dışı sıkıştırma oranı (yüksek açılmış boyut)", zero_comp.reasons)

    def test_turkish_case_folding(self):
        self.make(["ŞİFRE_LİSTESİ.txt", "GİZLİ-NOT.pdf", "FIYAT-2026.txt"])
        records = scan_zip(self.p, "general")
        self.assertEqual([r.level for r in records], ["high", "high", "review"])

    def test_duplicate_paths_flagged(self):
        with zipfile.ZipFile(self.p, "w") as z:
            z.writestr("rapor.pdf", "v1")
            z.writestr("RAPOR.pdf", "v2")
            z.writestr("./rapor.pdf", "v3")
        records = scan_zip(self.p, "general")
        self.assertEqual(len(records), 3)
        for record in records:
            self.assertEqual(record.level, "review")
            self.assertIn("Arşivde yinelenen dosya yolu", record.reasons)

    def test_invalid_rules_file(self):
        bad_rules = Path(self.tmp.name) / "bad_rules.json"
        bad_rules.write_text('{"general": [{"pattern": "*.txt", "level": "invalid"}]}', encoding="utf-8")
        self.make(["a.txt"])
        self.assertRaises(ScanError, scan_zip, self.p, "general", bad_rules)

    def test_extension_allowlist_profile(self):
        self.make(["rapor.pdf", "render.png", "notlar.docx", "kaynak.dwg"])
        records_tr = scan_archive(self.p, profile="pdf_and_images", lang="tr")
        self.assertEqual([r.level for r in records_tr], ["none", "none", "review", "review"])
        self.assertIn("İzin verilen uzantı listesi dışında", records_tr[2].reasons)

        records_en = scan_archive(self.p, profile="pdf_and_images", lang="en")
        self.assertIn("File extension not in delivery allowlist", records_en[2].reasons)

    def test_ignore_patterns_and_security_protection(self):
        self.make(["fiyat-teklifi.xlsx", "taslak/source.dwg", "../escape.txt"])
        ignore_file = Path(self.tmp.name) / ".zipfreniignore"
        ignore_file.write_text("# Bilinçli gönderilenler\n*.xlsx\ntaslak/*\n*.txt\n", encoding="utf-8")

        records = scan_archive(self.p, profile="architecture", auto_ignore=True)
        by_name = {r.name: r for r in records}
        self.assertEqual(by_name["fiyat-teklifi.xlsx"].level, "none")
        self.assertTrue(by_name["fiyat-teklifi.xlsx"].ignored)
        self.assertEqual(by_name["taslak/source.dwg"].level, "none")
        self.assertTrue(by_name["taslak/source.dwg"].ignored)
        # Path traversal security warnings MUST NOT be silenced by .zipfreniignore
        self.assertEqual(by_name["../escape.txt"].level, "high")
        self.assertFalse(by_name["../escape.txt"].ignored)

    def test_tar_gz_read_only_and_symlink_detection(self):
        tar_path = self.make_tar(
            "bundle.tar.gz",
            [
                ("docs/", b"", tarfile.DIRTYPE, ""),
                ("docs/rapor.pdf", b"pdf-bytes", tarfile.REGTYPE, ""),
                ("app/.env", b"KEY=VAL", tarfile.REGTYPE, ""),
                ("link_outside", b"", tarfile.SYMTYPE, "/etc/passwd"),
            ],
        )
        with (
            patch.object(tarfile.TarFile, "extract", side_effect=AssertionError("extract")),
            patch.object(tarfile.TarFile, "extractfile", side_effect=AssertionError("extractfile")),
        ):
            records = scan_archive(tar_path, profile="general", lang="en")
        self.assertEqual([r.name for r in records], ["docs/rapor.pdf", "app/.env", "link_outside"])
        self.assertEqual([r.level for r in records], ["none", "high", "high"])
        self.assertIn("Sensitive environment config file", records[1].reasons)
        self.assertIn("Symbolic or hard link entry (target may be unsafe)", records[2].reasons)

    def test_nested_zip_inspection_with_depth_limit(self):
        # Level 2 nested zip (deepest)
        lvl2_buf = io.BytesIO()
        with zipfile.ZipFile(lvl2_buf, "w") as z2:
            z2.writestr("deep_secret.key", "synthetic")

        # Level 1 nested zip containing a .env and lvl2.zip
        lvl1_buf = io.BytesIO()
        with zipfile.ZipFile(lvl1_buf, "w") as z1:
            z1.writestr("inner/.env", "synthetic")
            z1.writestr("lvl2.zip", lvl2_buf.getvalue())

        # Outer zip containing lvl1.zip and a corrupted nested zip
        with zipfile.ZipFile(self.p, "w") as outer:
            outer.writestr("rapor.pdf", "ok")
            outer.writestr("sub/lvl1.zip", lvl1_buf.getvalue())
            outer.writestr("broken.zip", b"not-a-valid-zip")

        # Depth 0 (default): never opens nested zip
        d0 = scan_archive(self.p, profile="general", nested_zip_depth=0)
        self.assertEqual([r.name for r in d0], ["rapor.pdf", "sub/lvl1.zip", "broken.zip"])

        # Depth 1: inspects lvl1.zip, stops before lvl2.zip, flags broken.zip safely
        d1 = scan_archive(self.p, profile="general", nested_zip_depth=1, lang="tr")
        by_name = {r.name: r for r in d1}
        self.assertIn("sub/lvl1.zip::inner/.env", by_name)
        self.assertEqual(by_name["sub/lvl1.zip::inner/.env"].level, "high")
        self.assertIn("sub/lvl1.zip::lvl2.zip", by_name)
        self.assertIn("İç ZIP derinlik sınırı aşıldı; incelenmedi", by_name["sub/lvl1.zip::lvl2.zip"].reasons)
        self.assertIn("İç ZIP üst verisi okunamadı", by_name["broken.zip"].reasons)
        # Outer inspected zip should not retain generic "not inspected" warning
        self.assertEqual(by_name["sub/lvl1.zip"].level, "none")

        # Depth 2: reaches deep_secret.key inside lvl2.zip
        d2 = scan_archive(self.p, profile="general", nested_zip_depth=2, lang="en")
        names_d2 = {r.name: r for r in d2}
        self.assertIn("sub/lvl1.zip::lvl2.zip::deep_secret.key", names_d2)
        self.assertEqual(names_d2["sub/lvl1.zip::lvl2.zip::deep_secret.key"].level, "high")

    def test_save_and_reload_rules_with_allowlist(self):
        rules_file = Path(self.tmp.name) / "custom_rules.json"
        data = {
            "general": [{"pattern": ".env", "level": "high", "reason": "Gizli", "reason_en": "Secret"}],
            "strict_pdf": {
                "label_tr": "Sadece PDF",
                "label_en": "PDF Only",
                "allowed_extensions": [".pdf"],
                "disallowed_level": "high",
                "rules": [],
            },
        }
        save_rules(data, rules_file)
        loaded = load_rules(rules_file)
        cfg = get_profile_config(loaded, "strict_pdf")
        self.assertEqual(cfg.allowed_extensions, (".pdf",))
        self.assertEqual(cfg.disallowed_level, "high")

    def test_examples(self):
        base = Path(__file__).resolve().parents[1] / "examples"
        self.assertTrue(all(e.level == "none" for e in scan_zip(base / "clean_delivery.zip", "pdf_and_images")))
        self.assertTrue(
            all(e.level == "none" for e in scan_archive(base / "sample_delivery.tar.gz", "pdf_and_images"))
        )
        self.assertEqual(
            sum(e.level != "none" for e in scan_zip(base / "risky_delivery.zip", "architecture")),
            5,
        )

    def test_cli_exit_codes_json_lang_and_reports(self):
        root = Path(__file__).resolve().parents[1]
        clean = root / "examples" / "clean_delivery.zip"
        risky = root / "examples" / "risky_delivery.zip"
        md_out = Path(self.tmp.name) / "out.md"
        html_out = Path(self.tmp.name) / "out.html"

        res_clean = subprocess.run(
            [sys.executable, str(root / "scanner.py"), str(clean), "--json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(res_clean.returncode, 0)
        data_clean = json.loads(res_clean.stdout)
        self.assertEqual(data_clean["archive"], "clean_delivery.zip")  # privacy: basename only
        self.assertEqual(data_clean["high"], 0)
        self.assertEqual(data_clean["review"], 0)

        res_risky = subprocess.run(
            [
                sys.executable,
                str(root / "scanner.py"),
                str(risky),
                "-p",
                "architecture",
                "--lang",
                "en",
                "--only-risk",
                "--json",
                "--report-md",
                str(md_out),
                "--report-html",
                str(html_out),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(res_risky.returncode, 1)
        data_risky = json.loads(res_risky.stdout)
        self.assertEqual(len(data_risky["entries"]), 5)
        self.assertTrue(md_out.is_file())
        self.assertTrue(html_out.is_file())
        self.assertIn("ZipFreni Delivery Inspection Report", md_out.read_text(encoding="utf-8"))
        self.assertIn("<html lang=\"en\">", html_out.read_text(encoding="utf-8"))

        # --fail-on high should exit 0 when only review warnings exist
        review_only_zip = Path(self.tmp.name) / "review_only.zip"
        with zipfile.ZipFile(review_only_zip, "w") as z:
            z.writestr("source.dwg", "synthetic")
        res_fail_high = subprocess.run(
            [
                sys.executable,
                str(root / "scanner.py"),
                str(review_only_zip),
                "-p",
                "architecture",
                "--fail-on",
                "high",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(res_fail_high.returncode, 0)

        cp1252_env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
        res_cp1252 = subprocess.run(
            [sys.executable, str(root / "scanner.py"), str(risky), "-p", "architecture"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=cp1252_env,
            check=False,
        )
        self.assertEqual(res_cp1252.returncode, 1)
        self.assertIn("KRİTİK", res_cp1252.stdout)

        res_missing = subprocess.run(
            [sys.executable, str(root / "scanner.py"), str(root / "does_not_exist.zip")],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(res_missing.returncode, 2)


class MainAndReportingTests(unittest.TestCase):
    def test_format_size(self):
        self.assertEqual(format_size(58, "tr"), "58 B")
        self.assertEqual(format_size(1536, "tr"), "1,5 KB")
        self.assertEqual(format_size(1536, "en"), "1.5 KB")
        self.assertEqual(format_size(2 * 1024 * 1024, "tr"), "2,0 MB")

    def test_filter_and_sort_entries(self):
        entries = [
            Entry("rapor.pdf", 100, "none", ()),
            Entry(".env", 50, "high", ("Hassas yapılandırma adı",)),
            Entry("fiyat.xlsx", 200, "review", ("Muhtemel ticari bilgi",)),
        ]
        sorted_by_level = filter_and_sort_entries(entries, sort_col="level")
        self.assertEqual([e.level for _, e in sorted_by_level], ["high", "review", "none"])

        only_risk = filter_and_sort_entries(entries, only_risk=True, search_query="fiyat")
        self.assertEqual(len(only_risk), 1)
        self.assertEqual(only_risk[0][1].name, "fiyat.xlsx")

    def test_summary_preserves_error_state_and_i18n(self):
        self.assertEqual(build_summary_text([], False, "Bozuk ZIP", "tr"), "Tarama başarısız")
        self.assertEqual(build_summary_text([], False, "Bad ZIP", "en"), "Scan failed")
        self.assertEqual(build_summary_text([], False, None, "tr"), "Henüz tarama yapılmadı.")
        self.assertEqual(build_summary_text([], False, None, "en"), "No scan run yet.")
        entries = [
            Entry(".env", 10, "high", ("Hassas",)),
            Entry("a.sql", 10, "review", ("SQL",)),
            Entry("ok.pdf", 10, "none", (), ignored=True),
        ]
        self.assertEqual(
            build_summary_text(entries, True, None, "tr"),
            "3 dosya  |  1 kritik  |  1 incele  |  1 eşleşme yok  |  1 susturuldu",
        )
        self.assertEqual(
            build_summary_text(entries, True, None, "en"),
            "3 files  |  1 critical  |  1 review  |  1 clean  |  1 suppressed",
        )

    def test_review_text_and_profile_labels(self):
        entries = [Entry(".env", 58, "high", ("Hassas yapılandırma adı",))]
        self.assertEqual(build_review_text(entries, {0}, include_details=False), ".env")
        self.assertIn("[Kritik uyarı] .env (58 B)", build_review_text(entries, {0}, include_details=True))
        self.assertEqual(profile_display_name("software", lang="tr"), "Yazılım projesi")
        self.assertEqual(profile_display_name("software", lang="en"), "Software project")
        self.assertEqual(profile_display_name("custom_team", lang="en"), "Custom team")
        self.assertEqual(parse_ignore_text("# comment\n *.xlsx \n\nfoo/*\n"), ["*.xlsx", "foo/*"])

    def test_reports_xss_and_privacy_basename(self):
        entries = [
            Entry("<script>alert(1)</script>.env", 58, "high", ("Hassas yapılandırma adı",)),
            Entry("fiyat.xlsx", 2048, "review", ("Muhtemel ticari bilgi",)),
        ]
        secret_local_path = r"C:\Users\private_user_name\Desktop\secret_client\delivery.zip"
        posix_local_path = "/home/private_user_name/secret_client/delivery.zip"
        html_doc = build_html_report(entries, {0, 1}, archive_name=secret_local_path, profile_name="Genel", lang="tr")
        md_doc = build_markdown_report(entries, {0, 1}, archive_name=posix_local_path, profile_name="Genel", lang="tr")

        # XSS escaped in HTML
        self.assertNotIn("<script>alert(1)</script>", html_doc)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;.env", html_doc)
        # Privacy: no local path leakage
        self.assertNotIn("private_user_name", html_doc)
        self.assertNotIn("private_user_name", md_doc)
        self.assertIn("delivery.zip", html_doc)
        self.assertIn("delivery.zip", md_doc)

    def test_write_report_all_formats(self):
        entries = [
            Entry(".env", 58, "high", ("Hassas yapılandırma adı",)),
            Entry("fiyat.xlsx", 2048, "review", ("Muhtemel ticari bilgi",)),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for ext in (".txt", ".csv", ".md", ".html"):
                out = Path(tmp) / f"rapor{ext}"
                write_report(out, entries, {0, 1}, archive_name="test.zip", profile_name="Genel", lang="tr")
                self.assertTrue(out.is_file())
                self.assertGreater(out.stat().st_size, 20)


if __name__ == "__main__":
    unittest.main()
