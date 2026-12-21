"""
ClamAV antivirus scanner for uploaded files.

Provides virus scanning via ClamAV daemon (clamd) with graceful fallback
when the daemon is not available. Designed to be called during file upload
validation — the scan is synchronous but fast for typical document sizes.

Usage:
    from common.virus_scanner import scan_file_for_viruses
    is_clean, result = scan_file_for_viruses(file_content_bytes)
"""

import logging
import os

from django.conf import settings

logger = logging.getLogger(__name__)

# Cache the client so we don't reconnect on every upload
_clamd_client = None
_clamd_available = None
_clamd_config = None


def _setting(name: str, default):
    value = os.getenv(name)
    if value not in (None, ""):
        return value
    return getattr(settings, name, default)


def _env_flag(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def get_clamd_config() -> tuple[str, int, bool]:
    """Return configured clamd connection details."""
    host = str(_setting("CLAMAV_HOST", "localhost"))
    try:
        port = int(_setting("CLAMAV_PORT", 3310))
    except (TypeError, ValueError):
        logger.warning("Invalid CLAMAV_PORT=%r. Falling back to 3310.", _setting("CLAMAV_PORT", 3310))
        port = 3310

    default_use_unix_socket = host in {"", "localhost", "127.0.0.1"}
    use_unix_socket = _env_flag("CLAMAV_USE_UNIX_SOCKET", default_use_unix_socket)
    return host, port, use_unix_socket


def get_clamd_client():
    """
    Get or create a persistent ClamAV daemon client.

    Tries Unix socket first when configured, then TCP using CLAMAV_HOST and
    CLAMAV_PORT. In Docker Compose this should point at the ``clamav`` service.
    Returns None if ClamAV is unavailable or not installed.
    """
    global _clamd_client, _clamd_available, _clamd_config  # noqa: PLW0603

    config = get_clamd_config()
    if _clamd_config != config:
        _clamd_client = None
        _clamd_available = None
        _clamd_config = config

    if _clamd_available is False:
        return None

    if _clamd_client is not None:
        try:
            _clamd_client.ping()
            return _clamd_client
        except Exception:
            # The cached connection is stale — reset and re-connect below.
            _clamd_client = None

    try:
        import pyclamd

        host, port, use_unix_socket = config
        cd = None
        if use_unix_socket:
            try:
                cd = pyclamd.ClamdUnixSocket()
                cd.ping()
            except pyclamd.ConnectionError:
                cd = None
            except Exception:
                # Non-connection error (e.g. permission, unexpected API change).
                cd = None

        if cd is None:
            try:
                cd = pyclamd.ClamdNetworkSocket(host=host, port=port)
                cd.ping()
            except pyclamd.ConnectionError:
                cd = None
            except Exception:
                cd = None

        if cd is None:
            _clamd_available = False
            logger.warning("ClamAV daemon unavailable at %s:%s", host, port)
            return None

        _clamd_client = cd
        _clamd_available = True
        logger.info("ClamAV daemon connected successfully at %s:%s", host, port)
        return _clamd_client

    except ImportError:
        _clamd_available = False
        logger.debug("pyclamd not installed. Antivirus scanning disabled.")
    except Exception:
        # Truly unexpected error — log full traceback so it is diagnosable.
        _clamd_available = False
        logger.exception("Unexpected error while initialising ClamAV client")

    return None


def scan_file_for_viruses(file_content: bytes) -> tuple[bool, str]:
    """
    Scan file content for viruses using ClamAV.

    Args:
        file_content: Raw bytes of the file to scan.

    Returns:
        A tuple of (is_clean, result_message):
        - ``(True, 'clean')`` — no threats detected.
        - ``(True, 'scanner_unavailable')`` — scanner not reachable; caller
          decides whether to accept or reject.
        - ``(False, 'infected: <virus_name>')`` — threat found.
        - ``(True, 'error: <message>')`` — scan error; caller decides.
    """
    client = get_clamd_client()
    if client is None:
        return True, "scanner_unavailable"

    try:
        import pyclamd
    except ImportError:
        return True, "scanner_unavailable"

    try:
        result = client.scan_stream(file_content)
        if result is None:
            return True, "clean"

        # pyclamd returns: {stream: ('FOUND', 'virus_name')}
        for _stream, (status, virus_name) in result.items():
            if status == "FOUND":
                logger.warning("Virus detected in uploaded file: %s", virus_name)
                return False, f"infected: {virus_name}"

        return True, "clean"

    except pyclamd.ConnectionError as exc:
        # Lost the connection mid-scan — reset so the next call reconnects.
        logger.warning("ClamAV connection lost during scan: %s", exc)
        global _clamd_client  # noqa: PLW0603
        _clamd_client = None
        return True, f"error: {exc}"

    except Exception as exc:
        # Unexpected scan-level error — log full traceback for diagnosis.
        logger.exception("Unexpected antivirus scan error")
        return True, f"error: {exc}"
