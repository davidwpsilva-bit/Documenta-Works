"""Bounded recovery for Drive ancestry and PDF text."""

from collections import deque
from contextlib import contextmanager
import io
import logging
import threading
import time

from .drive import DriveError, FOLDER
from .local_ocr import recognize_pdf_image
from .operation_budget import BudgetExceeded, check_budget


def find_live_folder_path(api, root_id, target_id, path_hint):
    """Return listed folders between the authorized root and the target."""
    queue = deque([(root_id, [])])
    seen = {root_id}
    deadline = time.monotonic() + 15
    folders = entries = 0
    while queue:
        check_budget()
        folders += 1
        if folders > 100 or time.monotonic() >= deadline:
            raise DriveError("scope_limit")
        parent_id, path = queue.popleft()
        for folder in api.children(parent_id):
            check_budget()
            entries += 1
            if entries > 10000 or time.monotonic() >= deadline:
                raise DriveError("scope_limit")
            if folder.get("mimeType") != FOLDER or folder.get("trashed"):
                continue
            fid = folder.get("id")
            if not isinstance(fid, str) or fid in seen:
                continue
            next_path = [*path, folder]
            if fid == target_id:
                return next_path
            seen.add(fid)
            depth = len(path)
            if depth < len(path_hint) and folder.get("name") == path_hint[depth]:
                queue.appendleft((fid, next_path))
            else:
                queue.append((fid, next_path))
    raise DriveError("outside_scope")


def recover_pdf_text(payload, max_chars):
    """Recover selectable or scanned text without persisting content."""
    try:
        from pypdf import PdfReader
        parts = []
        remaining = max_chars
        with _quiet_pdf_logs():
            reader = PdfReader(io.BytesIO(payload), strict=False)
            if reader.is_encrypted or len(reader.pages) > 500:
                raise DriveError("pdf_text_unavailable")
            ocr_attempts = 0
            for page in reader.pages:
                check_budget()
                if remaining <= 0:
                    break
                extracted = (page.extract_text() or "").strip()
                if not extracted and ocr_attempts < 4:
                    check_budget()
                    for position in range(min(len(page.images), 4 - ocr_attempts)):
                        check_budget()
                        ocr_attempts += 1
                        try:
                            image = page.images[position].image
                            if image is not None:
                                extracted = recognize_pdf_image(image)
                        except BudgetExceeded:
                            raise
                        except (OSError, ValueError, TypeError):
                            continue
                        if extracted:
                            break
                if extracted:
                    piece = (extracted + "\n")[:remaining]
                    parts.append(piece)
                    remaining -= len(piece)
            check_budget()
        if parts:
            return "".join(parts)
    except (DriveError, BudgetExceeded):
        raise
    except Exception:
        pass
    raise DriveError("pdf_text_unavailable")


@contextmanager
def _quiet_pdf_logs():
    owner = threading.get_ident()

    class PrivateFilter(logging.Filter):
        def filter(self, record):
            return record.thread != owner

    log_filter = PrivateFilter()
    names = ["pypdf", *(name for name in tuple(logging.Logger.manager.loggerDict)
                        if name.startswith("pypdf."))]
    loggers = [logging.getLogger(name) for name in names]
    for logger in loggers:
        logger.addFilter(log_filter)
    try:
        yield
    finally:
        for logger in loggers:
            logger.removeFilter(log_filter)
