"""Bilingual (Turkish / English) localization strings for ZipFreni."""
from __future__ import annotations

SUPPORTED_LANGS: tuple[str, ...] = ("tr", "en")

UI_STRINGS: dict[str, dict[str, str]] = {
    "tr": {
        "window_title": "ZipFreni — Teslimat kontrolü",
        "subtitle": "Göndermeden önce kontrol et. • Yerel • Salt okunur • ZIP / TAR",
        "choose_archive": "Arşiv seç…",
        "no_archive": "Arşiv seçilmedi (pencereye sürükleyip bırakabilirsiniz)",
        "archive_unreadable": "Arşiv okunamadı",
        "profile_label": "Profil:",
        "lang_label": "Dil:",
        "rules_btn": "Kurallar…",
        "ignore_btn": "İzin listesi…",
        "not_scanned": "Henüz tarama yapılmadı.",
        "scan_failed": "Tarama başarısız",
        "only_risk": "Yalnızca işaretlenenler",
        "nested_zip": "İç ZIP'leri incele",
        "search_label": "Ara:",
        "clear_selection": "Seçimi temizle",
        "select_risks": "Uyarıları seç",
        "col_mark": "Seç",
        "col_name": "Arşiv içi dosya",
        "col_size": "Boyut",
        "col_level": "Durum",
        "col_reason": "Uyarı nedeni",
        "level_high": "Kritik uyarı",
        "level_review": "İncele",
        "level_none": "Eşleşme yok",
        "cli_level_high": "KRİTİK",
        "cli_level_review": "İNCELE",
        "cli_level_none": "TEMİZ ",
        "selected_count": "{count} dosya seçildi",
        "copied_count": "{count} dosya panoya kopyalandı",
        "report_saved": "Rapor kaydedildi: {name}",
        "ignore_loaded": "İzin listesi yüklendi: {count} kalıp",
        "ignore_cleared": "İzin listesi temizlendi",
        "copy_btn": "İnceleme listesini kopyala",
        "export_btn": "Raporu dışa aktar…",
        "disclaimer": (
            "Yalnızca dosya adları ve arşiv üst verileri incelenir; diske çıkarma yapılmaz. "
            "Uyarı yoksa bile dosya güvenli sayılmaz."
        ),
        "summary_line": "{total} dosya  |  {high} kritik  |  {review} incele  |  {clean} eşleşme yok",
        "summary_ignored_suffix": "  |  {ignored} susturuldu",
        "err_read_title": "Arşiv okunamadı",
        "err_save_title": "Rapor kaydedilemedi",
        "filedialog_archives": "Desteklenen arşivler",
        "filedialog_zip": "ZIP arşivi",
        "filedialog_tar": "TAR arşivi",
        "filedialog_all": "Tüm dosyalar",
        "report_html": "HTML raporu",
        "report_md": "Markdown raporu",
        "report_txt": "Metin raporu",
        "report_csv": "CSV tablosu",
        "ignore_dialog_title": "İzin Listesi (.zipfreniignore)",
        "ignore_dialog_help": (
            "Her satıra bir dosya kalıbı yazın (örn. *.xlsx, taslak/*). "
            "'#' ile başlayan satırlar yorumdur. Yalnızca yerel olarak uygulanır."
        ),
        "ignore_load_file": "Dosyadan yükle…",
        "ignore_save_file": ".zipfreniignore kaydet…",
        "ignore_apply": "Uygula",
        "ignore_clear": "Temizle",
        "cancel": "İptal",
        "close": "Kapat",
        "save": "Kaydet",
        "rule_editor_title": "Kural ve Profil Düzenleyici",
        "rule_editor_profile": "Profil:",
        "rule_editor_new_profile": "Yeni profil",
        "rule_editor_del_profile": "Profili sil",
        "rule_editor_allowlist": "İzin verilen uzantılar (boş = sınırsız, örn. .pdf, .png, .jpg):",
        "rule_editor_pattern": "Kalıp (pattern):",
        "rule_editor_level": "Düzey:",
        "rule_editor_reason_tr": "Açıklama (TR):",
        "rule_editor_reason_en": "Açıklama (EN, isteğe bağlı):",
        "rule_editor_add_rule": "Kural ekle",
        "rule_editor_remove_rule": "Seçili kuralı sil",
        "rule_editor_import": "İçe aktar…",
        "rule_editor_export": "Dışa aktar…",
        "rule_editor_saved": "Kurallar kaydedildi.",
        "rule_editor_new_prompt": "Yeni profil anahtarı (örn. hukuk, muhasebe):",
        "rule_editor_invalid_profile": "Geçerli bir profil adı girin (yalnızca harf, rakam, _ veya -).",
        "rule_editor_general_locked": "'general' profili silinemez.",
        "rule_editor_fill_fields": "Kalıp ve açıklama alanları boş bırakılamaz.",
        "report_title": "ZipFreni Teslimat Kontrol Raporu",
        "report_archive": "Arşiv",
        "report_profile": "Profil",
        "report_date": "Tarih (UTC)",
        "report_mode": "Kapsam",
        "report_mode_selected": "Seçili kayıtlar",
        "report_mode_all": "Tüm kayıtlar",
        "report_total": "Toplam dosya",
        "report_high": "Kritik uyarı",
        "report_review": "İncele",
        "report_clean": "Eşleşme yok",
        "report_ignored": "Susturulan (.zipfreniignore)",
        "report_footer_note": (
            "Bu rapor yalnızca arşiv üst verilerine (dosya adları, boyut ve bayraklar) dayanır. "
            "Dosya içerikleri açılmamış ve okunmamıştır."
        ),
        "report_no_entries": "Listelenecek kayıt bulunamadı.",
    },
    "en": {
        "window_title": "ZipFreni — Delivery Inspector",
        "subtitle": "Check before you send. • Local • Read-only • ZIP / TAR",
        "choose_archive": "Select archive…",
        "no_archive": "No archive selected (or drag & drop a file here)",
        "archive_unreadable": "Archive unreadable",
        "profile_label": "Profile:",
        "lang_label": "Language:",
        "rules_btn": "Rules…",
        "ignore_btn": "Allowlist…",
        "not_scanned": "No scan run yet.",
        "scan_failed": "Scan failed",
        "only_risk": "Flagged only",
        "nested_zip": "Inspect nested ZIPs",
        "search_label": "Search:",
        "clear_selection": "Clear selection",
        "select_risks": "Select warnings",
        "col_mark": "Sel",
        "col_name": "Archive entry",
        "col_size": "Size",
        "col_level": "Status",
        "col_reason": "Reason",
        "level_high": "Critical warning",
        "level_review": "Review",
        "level_none": "No match",
        "cli_level_high": "CRITICAL",
        "cli_level_review": "REVIEW  ",
        "cli_level_none": "CLEAN   ",
        "selected_count": "{count} file(s) selected",
        "copied_count": "{count} file(s) copied to clipboard",
        "report_saved": "Report saved: {name}",
        "ignore_loaded": "Allowlist loaded: {count} pattern(s)",
        "ignore_cleared": "Allowlist cleared",
        "copy_btn": "Copy review list",
        "export_btn": "Export report…",
        "disclaimer": (
            "Only filenames and archive metadata are inspected; nothing is extracted. "
            "No warnings does not guarantee a file is safe."
        ),
        "summary_line": "{total} files  |  {high} critical  |  {review} review  |  {clean} clean",
        "summary_ignored_suffix": "  |  {ignored} suppressed",
        "err_read_title": "Could not read archive",
        "err_save_title": "Could not save report",
        "filedialog_archives": "Supported archives",
        "filedialog_zip": "ZIP archive",
        "filedialog_tar": "TAR archive",
        "filedialog_all": "All files",
        "report_html": "HTML report",
        "report_md": "Markdown report",
        "report_txt": "Text report",
        "report_csv": "CSV table",
        "ignore_dialog_title": "Allowlist (.zipfreniignore)",
        "ignore_dialog_help": (
            "Enter one glob pattern per line (e.g. *.xlsx, drafts/*). "
            "Lines starting with '#' are comments. Applied locally only."
        ),
        "ignore_load_file": "Load from file…",
        "ignore_save_file": "Save .zipfreniignore…",
        "ignore_apply": "Apply",
        "ignore_clear": "Clear",
        "cancel": "Cancel",
        "close": "Close",
        "save": "Save",
        "rule_editor_title": "Rule & Profile Editor",
        "rule_editor_profile": "Profile:",
        "rule_editor_new_profile": "New profile",
        "rule_editor_del_profile": "Delete profile",
        "rule_editor_allowlist": "Allowed extensions (empty = unrestricted, e.g. .pdf, .png, .jpg):",
        "rule_editor_pattern": "Pattern:",
        "rule_editor_level": "Level:",
        "rule_editor_reason_tr": "Reason (TR):",
        "rule_editor_reason_en": "Reason (EN, optional):",
        "rule_editor_add_rule": "Add rule",
        "rule_editor_remove_rule": "Delete selected rule",
        "rule_editor_import": "Import…",
        "rule_editor_export": "Export…",
        "rule_editor_saved": "Rules saved.",
        "rule_editor_new_prompt": "New profile key (e.g. legal, finance):",
        "rule_editor_invalid_profile": "Enter a valid profile key (letters, digits, _ or -).",
        "rule_editor_general_locked": "The 'general' profile cannot be deleted.",
        "rule_editor_fill_fields": "Pattern and reason fields cannot be empty.",
        "report_title": "ZipFreni Delivery Inspection Report",
        "report_archive": "Archive",
        "report_profile": "Profile",
        "report_date": "Date (UTC)",
        "report_mode": "Scope",
        "report_mode_selected": "Selected entries",
        "report_mode_all": "All entries",
        "report_total": "Total files",
        "report_high": "Critical warnings",
        "report_review": "Review",
        "report_clean": "Clean",
        "report_ignored": "Suppressed (.zipfreniignore)",
        "report_footer_note": (
            "This report is based solely on archive metadata (filenames, sizes, and flags). "
            "No file payloads were extracted or read."
        ),
        "report_no_entries": "No entries to display.",
    },
}

BUILTIN_PROFILE_LABELS: dict[str, dict[str, str]] = {
    "tr": {
        "general": "Genel",
        "architecture": "Mimarlık ofisi",
        "software": "Yazılım projesi",
        "pdf_and_images": "Yalnızca PDF ve Görsel",
    },
    "en": {
        "general": "General",
        "architecture": "Architecture studio",
        "software": "Software project",
        "pdf_and_images": "PDF & Images Only",
    },
}

SCANNER_MESSAGES: dict[str, dict[str, str]] = {
    "tr": {
        "path_anomaly": "Olağan dışı arşiv içi yol",
        "encrypted": "Şifreli kayıt; içerik incelenmedi",
        "suspicious_ratio": "Olağan dışı sıkıştırma oranı (yüksek açılmış boyut)",
        "duplicate_path": "Arşivde yinelenen dosya yolu",
        "symlink_entry": "Sembolik veya sabit bağlantı kaydı (hedef riskli olabilir)",
        "special_device": "Özel aygıt veya FIFO kaydı",
        "disallowed_ext": "İzin verilen uzantı listesi dışında",
        "nested_zip_skipped_encrypted": "İç ZIP şifreli; içerik incelenmedi",
        "nested_zip_skipped_large": "İç ZIP 32 MiB sınırını aşıyor; incelenmedi",
        "nested_zip_skipped_depth": "İç ZIP derinlik sınırı aşıldı; incelenmedi",
        "nested_zip_unreadable": "İç ZIP üst verisi okunamadı",
    },
    "en": {
        "path_anomaly": "Suspicious archive path",
        "encrypted": "Encrypted entry; payload not inspected",
        "suspicious_ratio": "Unusual compression ratio (large uncompressed size)",
        "duplicate_path": "Duplicate file path in archive",
        "symlink_entry": "Symbolic or hard link entry (target may be unsafe)",
        "special_device": "Special device or FIFO entry",
        "disallowed_ext": "File extension not in delivery allowlist",
        "nested_zip_skipped_encrypted": "Nested ZIP is encrypted; not inspected",
        "nested_zip_skipped_large": "Nested ZIP exceeds 32 MiB limit; not inspected",
        "nested_zip_skipped_depth": "Nested ZIP depth limit reached; not inspected",
        "nested_zip_unreadable": "Nested ZIP metadata could not be read",
    },
}


def normalize_lang(lang: str | None) -> str:
    """Return 'en' or 'tr', defaulting to 'tr'."""
    if lang and lang.strip().lower().startswith("en"):
        return "en"
    return "tr"


def tr(key: str, lang: str = "tr", **kwargs: object) -> str:
    """Translate a UI key with optional format arguments."""
    code = normalize_lang(lang)
    table = UI_STRINGS.get(code, UI_STRINGS["tr"])
    template = table.get(key, UI_STRINGS["tr"].get(key, key))
    return template.format(**kwargs) if kwargs else template


def scanner_msg(key: str, lang: str = "tr") -> str:
    """Translate a built-in scanner metadata warning."""
    code = normalize_lang(lang)
    table = SCANNER_MESSAGES.get(code, SCANNER_MESSAGES["tr"])
    return table.get(key, SCANNER_MESSAGES["tr"].get(key, key))


def level_label(level: str, lang: str = "tr") -> str:
    """Return localized display label for a risk level."""
    return tr(f"level_{level}", lang)
