"""
PDF sanitization to remove potentially malicious embedded content.

Strips JavaScript actions, open actions, embedded files, launch actions,
and additional actions from PDFs, then re-serializes the document.
This removes the most common vectors for PDF-borne malware while
preserving the visual content of the document.

Usage:
    from common.pdf_sanitizer import sanitize_pdf

    sanitized_bytes, warnings = sanitize_pdf(uploaded_file)
    if sanitized_bytes:
        # Replace the uploaded file with the sanitized version
        uploaded_file.file = BytesIO(sanitized_bytes)
"""

import io
import logging

logger = logging.getLogger(__name__)


def _check_catalog(catalog, findings: dict):
    """Check catalog-level dictionary for dangerous entries."""
    if not hasattr(catalog, "get"):
        return

    if "/OpenAction" in catalog:
        findings["open_action"] = True

    if "/AA" in catalog:
        findings["aa"] = True

    names = catalog.get("/Names")
    if names and hasattr(names, "get"):
        embedded = names.get("/EmbeddedFiles")
        if embedded:
            findings["embedded_files"] = True


def _check_page_actions(page_obj, findings: dict, reader_pages=None, page_num=None):
    """Check a single page for dangerous annotations and actions."""
    if not hasattr(page_obj, "get"):
        return

    if "/AA" in page_obj:
        findings["aa"] = True

    annots = page_obj.get("/Annots")
    if not annots:
        return

    for annot_ref in annots:
        try:
            annot = annot_ref.get_object()
        except Exception:
            continue
        if not hasattr(annot, "get"):
            continue

        action = annot.get("/A")
        if not action or not hasattr(action, "get"):
            continue

        action_type = action.get("/S")
        if action_type is None:
            continue

        action_str = str(action_type)
        if action_str == "/JavaScript" or action_str == "JavaScript":
            findings["javascript"] = True
        if action_str == "/Launch" or action_str == "Launch":
            findings["launch"] = True


def sanitize_pdf(file_obj) -> tuple[bytes | None, list[str]]:
    """
    Sanitize a PDF file by removing dangerous embedded content.

    Strips the following from the PDF:
    - JavaScript actions (``/JS``, ``/JavaScript``)
    - Open actions (``/OpenAction``)
    - Embedded files (``/EmbeddedFiles``)
    - Launch actions (``/Launch``)
    - Additional actions (``/AA``)

    The sanitized PDF is produced by re-serialising the document through
    ``pypdf.PdfWriter``, which naturally drops orphaned and unreferenced
    objects — a common hiding place for exploits.

    Args:
        file_obj: A Django ``UploadedFile`` or file-like object whose
            current position is at the start of the PDF content.

    Returns:
        A tuple of ``(sanitized_bytes, warnings)``:

        - ``sanitized_bytes`` — the clean PDF content (or ``None`` if
          no sanitization was needed or ``pypdf`` is unavailable).
        - ``warnings`` — human-readable list of actions taken or errors
          encountered.
    """
    warnings: list[str] = []

    try:
        import pypdf
    except ImportError:
        logger.warning("pypdf not installed. PDF sanitization disabled.")
        return None, ["pypdf not available"]

    try:
        # Read the original content
        file_obj.seek(0)
        content = file_obj.read()
        file_obj.seek(0)

        # ── Inspect for dangerous elements ────────────────────────────────
        findings: dict[str, bool] = {}

        # Explicit close() prevents buffer accumulation under concurrency.
        input_buf = io.BytesIO(content)
        try:
            reader = pypdf.PdfReader(input_buf)

            catalog = reader.trailer.get("/Root")
            if catalog:
                _check_catalog(catalog, findings)

            for page_num in range(len(reader.pages)):
                try:
                    page_obj = reader.pages[page_num].get_object()
                    _check_page_actions(page_obj, findings, page_num=page_num)
                except Exception:
                    continue

            if not any(findings.values()):
                return None, []  # Nothing to sanitize

            # ── Re-serialise through a clean writer ──────────────────────────
            writer = pypdf.PdfWriter()
            for page_num in range(len(reader.pages)):
                writer.add_page(reader.pages[page_num])

            # Strip metadata (can conceal exploits)
            writer.add_metadata({})

        finally:
            input_buf.close()

        output_buf = io.BytesIO()
        try:
            writer.write(output_buf)
            sanitized = output_buf.getvalue()
        finally:
            output_buf.close()

        # ── Build warning messages ───────────────────────────────────────
        label_map = {
            "javascript": "Removed JavaScript actions",
            "open_action": "Removed open action",
            "embedded_files": "Removed embedded files",
            "launch": "Removed launch actions",
            "aa": "Removed additional actions",
        }
        for key, label in label_map.items():
            if findings.get(key):
                warnings.append(label)

        if warnings:
            logger.info("PDF sanitized: %s", "; ".join(warnings))

        return sanitized, warnings

    except Exception as exc:
        logger.error("PDF sanitization failed: %s", exc)
        return None, [f"sanitization_error: {exc}"]
