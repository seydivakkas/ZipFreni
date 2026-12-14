# Local Verification

Windows 11 / Python 3.13.15 (Tkinter 8.6 live desktop + CLI + TAR + nested ZIP + reporting verification).

```text
test_filter_and_sort_entries (test_scanner.MainAndReportingTests.test_filter_and_sort_entries) ... ok
test_format_size (test_scanner.MainAndReportingTests.test_format_size) ... ok
test_reports_xss_and_privacy_basename (test_scanner.MainAndReportingTests.test_reports_xss_and_privacy_basename) ... ok
test_review_text_and_profile_labels (test_scanner.MainAndReportingTests.test_review_text_and_profile_labels) ... ok
test_summary_preserves_error_state_and_i18n (test_scanner.MainAndReportingTests.test_summary_preserves_error_state_and_i18n) ... ok
test_write_report_all_formats (test_scanner.MainAndReportingTests.test_write_report_all_formats) ... ok
test_cli_exit_codes_json_lang_and_reports (test_scanner.ScannerTests.test_cli_exit_codes_json_lang_and_reports) ... ok
test_duplicate_paths_flagged (test_scanner.ScannerTests.test_duplicate_paths_flagged) ... ok
test_empty_and_dirs (test_scanner.ScannerTests.test_empty_and_dirs) ... ok
test_encrypted_flag_and_suspicious_ratio (test_scanner.ScannerTests.test_encrypted_flag_and_suspicious_ratio) ... ok
test_entry_limit (test_scanner.ScannerTests.test_entry_limit) ... ok
test_examples (test_scanner.ScannerTests.test_examples) ... ok
test_extension_allowlist_profile (test_scanner.ScannerTests.test_extension_allowlist_profile) ... ok
test_file_limit (test_scanner.ScannerTests.test_file_limit) ... ok
test_ignore_patterns_and_security_protection (test_scanner.ScannerTests.test_ignore_patterns_and_security_protection) ... ok
test_invalid_rules_file (test_scanner.ScannerTests.test_invalid_rules_file) ... ok
test_invalid_zip (test_scanner.ScannerTests.test_invalid_zip) ... ok
test_list_profiles (test_scanner.ScannerTests.test_list_profiles) ... ok
test_nested_zip_inspection_with_depth_limit (test_scanner.ScannerTests.test_nested_zip_inspection_with_depth_limit) ... ok
test_path_traversal_and_control_chars (test_scanner.ScannerTests.test_path_traversal_and_control_chars) ... ok
test_profile (test_scanner.ScannerTests.test_profile) ... ok
test_rules_and_no_member_reads (test_scanner.ScannerTests.test_rules_and_no_member_reads) ... ok
test_save_and_reload_rules_with_allowlist (test_scanner.ScannerTests.test_save_and_reload_rules_with_allowlist) ... ok
test_tar_gz_read_only_and_symlink_detection (test_scanner.ScannerTests.test_tar_gz_read_only_and_symlink_detection) ... ok
test_turkish_case_folding (test_scanner.ScannerTests.test_turkish_case_folding) ... ok
test_unknown_profile (test_scanner.ScannerTests.test_unknown_profile) ... ok

----------------------------------------------------------------------
Ran 26 tests in 1.406s

OK
```

- `py_compile`: PASS (`i18n.py`, `reporting.py`, `scanner.py`, `main.py`, `build.py`, `examples/generate.py`, `tests/test_scanner.py`)
- ZIP + TAR.GZ + nested ZIP + `.zipfreniignore` + extension allowlist + HTML/Markdown reporting: PASS
- CLI smoke (`cp1252` UTF-8, `--lang en`, `--fail-on high`, `--report-md`, `--report-html`): PASS
- Tkinter live desktop window (Windows 11, 1080x680): PASS — verified bilingual TR/EN switching, `.zipfreniignore` suppression, rule editor, drag-and-drop hook, and refreshed `assets/screenshot.png` + `assets/demo.gif`.
