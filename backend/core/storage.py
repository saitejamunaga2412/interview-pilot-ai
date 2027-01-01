"""
Persistent media storage abstraction and ownership verification (FILE-01 / FILE-02 / FILE-03).

Preserves the existing disk-based UPLOAD_DIR layout (photos/ and resumes/) without
requiring GridFS, while enforcing:
- Strict Path.resolve() + Path.is_relative_to() containment (never str.startswith)
- Rejection of path traversal segments, path separators, null bytes, and symlink escapes
- Server-controlled media ownership verification against user metadata
- Compatibility with legacy /uploads/{category}/{filename} references
"""

import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Protocol, Set, Tuple
from urllib.parse import unquote

from core.config import settings

ALLOWED_MEDIA_CATEGORIES: Set[str] = {"photos", "resumes"}

_MEDIA_URL_PATTERN = re.compile(
    r"^(?:https?://[^/]+)?/(?:uploads|api/profile/media)/(photos|resumes)/([^/?#]+)$"
)


class StorageProvider(Protocol):
    """Storage backend contract for user photos and resumes."""

    def resolve_category_dir(self, category: str) -> Path:
        ...

    def resolve_safe_path(self, category: str, filename: str) -> Path:
        ...

    def save_bytes(self, category: str, filename: str, content: bytes) -> Path:
        ...

    def read_bytes(self, category: str, filename: str) -> bytes:
        ...

    def delete_file(self, category: str, filename: str) -> bool:
        ...


def _validate_category_and_filename(category: str, filename: str) -> Tuple[str, str]:
    cat = (category or "").strip().lower()
    if cat not in ALLOWED_MEDIA_CATEGORIES:
        raise ValueError(f"Unsupported media category: '{category}'.")

    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("Invalid media filename.")

    decoded = unquote(filename).strip()
    if (
        "\x00" in decoded
        or "/" in decoded
        or "\\" in decoded
        or ".." in decoded
        or decoded in (".", "..")
    ):
        raise ValueError("Invalid or unsafe media filename.")

    if Path(decoded).name != decoded:
        raise ValueError("Nested path segments are not permitted in media filenames.")

    return cat, decoded


def extract_media_ref(raw_url: Optional[str]) -> Optional[Tuple[str, str]]:
    """Parse a stored media URL into (category, filename), enforcing safe filename checks."""
    if not isinstance(raw_url, str):
        return None
    cleaned = raw_url.strip()
    if not cleaned:
        return None
    match = _MEDIA_URL_PATTERN.match(cleaned)
    if not match:
        return None
    raw_cat, raw_name = match.group(1), match.group(2)
    try:
        return _validate_category_and_filename(raw_cat, raw_name)
    except ValueError:
        return None


def build_media_asset_record(category: str, filename: str, url: str) -> Dict[str, Any]:
    """Construct server-controlled ownership metadata for an uploaded file."""
    cat, clean_name = _validate_category_and_filename(category, filename)
    return {
        "category": cat,
        "filename": clean_name,
        "url": url,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }


def collect_user_media_refs(user_doc: Optional[Dict[str, Any]]) -> Set[Tuple[str, str]]:
    """Extract all positively verified (category, filename) references from user metadata."""
    refs: Set[Tuple[str, str]] = set()
    if not isinstance(user_doc, dict):
        return refs

    candidates = [
        user_doc.get("profilePhoto"),
        user_doc.get("resumeUrl"),
    ]
    career = user_doc.get("career")
    if isinstance(career, dict):
        candidates.append(career.get("resumeUrl"))

    pending_res = user_doc.get("pendingResumeDeletion")
    if isinstance(pending_res, dict):
        if pending_res.get("resumeUrl"):
            candidates.append(pending_res.get("resumeUrl"))
        if pending_res.get("filename"):
            try:
                refs.add(_validate_category_and_filename("resumes", str(pending_res["filename"])))
            except ValueError:
                pass

    for url in candidates:
        parsed = extract_media_ref(url)
        if parsed:
            refs.add(parsed)

    media_assets = user_doc.get("mediaAssets")
    if isinstance(media_assets, list):
        for entry in media_assets:
            if not isinstance(entry, dict):
                continue
            cat = entry.get("category")
            fname = entry.get("filename")
            if isinstance(cat, str) and isinstance(fname, str):
                try:
                    refs.add(_validate_category_and_filename(cat, fname))
                except ValueError:
                    pass
            elif isinstance(entry.get("url"), str):
                parsed = extract_media_ref(entry.get("url"))
                if parsed:
                    refs.add(parsed)

    return refs


def verify_user_owns_media_ref(
    user_doc: Optional[Dict[str, Any]],
    category: str,
    filename: str,
) -> bool:
    """Verify exact (category, filename) ownership strictly from server-stored user metadata."""
    try:
        target = _validate_category_and_filename(category, filename)
    except ValueError:
        return False
    owned_refs = collect_user_media_refs(user_doc)
    return target in owned_refs


class LocalDiskStorageProvider:
    """Local filesystem StorageProvider rooted at settings.UPLOAD_DIR."""

    def __init__(self, base_dir: Optional[Path] = None):
        self._explicit_base_dir = Path(base_dir) if base_dir is not None else None

    @property
    def base_dir(self) -> Path:
        root = self._explicit_base_dir if self._explicit_base_dir is not None else Path(settings.UPLOAD_DIR)
        return root.resolve()

    def resolve_category_dir(self, category: str) -> Path:
        cat = (category or "").strip().lower()
        if cat not in ALLOWED_MEDIA_CATEGORIES:
            raise ValueError(f"Unsupported media category: '{category}'.")
        base = self.base_dir
        raw_cat_dir = base / cat
        if raw_cat_dir.is_symlink():
            raise ValueError("Symlink category directories are forbidden.")
        resolved_cat_dir = raw_cat_dir.resolve()
        if not resolved_cat_dir.is_relative_to(base):
            raise ValueError("Category directory traverses outside base upload directory.")
        return resolved_cat_dir

    def resolve_safe_path(self, category: str, filename: str) -> Path:
        cat, clean_name = _validate_category_and_filename(category, filename)
        cat_dir = self.resolve_category_dir(cat)
        candidate = cat_dir / clean_name
        if candidate.is_symlink():
            raise ValueError("Symlink media targets are forbidden.")
        resolved_target = candidate.resolve()
        if not resolved_target.is_relative_to(cat_dir):
            raise ValueError("Path traversal or symlink escape detected.")
        return resolved_target

    def save_bytes(self, category: str, filename: str, content: bytes) -> Path:
        target_path = self.resolve_safe_path(category, filename)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = target_path.with_suffix(f"{target_path.suffix}.tmp.{uuid.uuid4().hex[:8]}")
        try:
            with open(temp_path, "wb") as f:
                f.write(content)
            temp_path.replace(target_path)
        except Exception:
            if temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass
            raise
        return target_path

    def read_bytes(self, category: str, filename: str) -> bytes:
        target_path = self.resolve_safe_path(category, filename)
        if not target_path.exists() or not target_path.is_file():
            raise FileNotFoundError(f"Media file '{filename}' not found.")
        return target_path.read_bytes()

    def delete_file(self, category: str, filename: str) -> bool:
        target_path = self.resolve_safe_path(category, filename)
        if not target_path.exists():
            return False
        if target_path.is_symlink() or not target_path.is_file():
            raise ValueError("Refusing to delete non-regular or symlink file.")
        target_path.unlink(missing_ok=True)
        return True


storage_provider = LocalDiskStorageProvider()
