"""Zero-API-key downloader with SHA-256 manifest tracking and archive fallbacks."""

from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from va_grid.config import (
    DATA_RAW_DIR,
    EIA861_ANNUAL_YEARS,
    EIA861_ANNUAL_ZIP_URLS,
    EIA861M_XLSX_URL,
    FRED_CSV_URLS,
    MANIFEST_PATH,
)

DEFAULT_TIMEOUT_SEC = (15, 45)
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) va-grid-research/0.1"


def _build_session() -> requests.Session:
    sess = requests.Session()
    retry = Retry(
        total=3,
        connect=3,
        read=3,
        backoff_factor=1.5,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )
    adapter = HTTPAdapter(max_retries=retry)
    sess.mount("https://", adapter)
    sess.mount("http://", adapter)
    return sess


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_downloaded_file(path: Path) -> None:
    """Reject soft-404 HTML error pages masquerading as ZIP, XLSX, or CSV downloads."""
    if not path.exists() or path.stat().st_size == 0:
        raise ValueError(f"Empty or missing file: {path.name}")
    header = path.read_bytes()[:256].lstrip().lower()
    if header.startswith((b"<!doctype html", b"<html")):
        raise ValueError(f"Soft-404 HTML page returned instead of {path.name}")
    suffix = path.suffix.lower()
    if suffix in (".zip", ".xlsx"):
        if not zipfile.is_zipfile(path):
            raise ValueError(f"Invalid ZIP/XLSX container for {path.name}")


def download_file(
    url: str,
    dest: Path,
    *,
    session: requests.Session | None = None,
    timeout: int | tuple[int, int] = DEFAULT_TIMEOUT_SEC,
) -> dict:
    """Download a single URL atomically, validate container magic, and return manifest metadata."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    sess = session or _build_session()
    tmp_path = dest.with_suffix(dest.suffix + ".part")

    resp = sess.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout, stream=True)
    resp.raise_for_status()

    with tmp_path.open("wb") as f:
        for chunk in resp.iter_content(chunk_size=1 << 16):
            if chunk:
                f.write(chunk)

    try:
        # Validate using target suffix semantics before promoting
        header = tmp_path.read_bytes()[:256].lstrip().lower()
        if header.startswith((b"<!doctype html", b"<html")):
            raise ValueError(f"Soft-404 HTML page returned from {url}")
        if dest.suffix.lower() in (".zip", ".xlsx") and not zipfile.is_zipfile(tmp_path):
            raise ValueError(f"Response from {url} is not a valid ZIP/XLSX archive")
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    tmp_path.replace(dest)
    return {
        "filename": dest.name,
        "url": url,
        "bytes": dest.stat().st_size,
        "sha256": sha256_file(dest),
        "downloaded_utc": datetime.now(timezone.utc).isoformat(),
        "http_status": resp.status_code,
    }


def download_with_fallback(
    urls: Iterable[str],
    dest: Path,
    *,
    session: requests.Session | None = None,
    timeout: int | tuple[int, int] = DEFAULT_TIMEOUT_SEC,
) -> dict:
    """Try candidate URLs in order until one succeeds and passes format validation."""
    errors: list[str] = []
    for url in urls:
        try:
            return download_file(url, dest, session=session, timeout=timeout)
        except (requests.RequestException, ValueError) as exc:
            errors.append(f"{url} -> {exc}")
    raise RuntimeError(f"All download candidates failed for {dest.name}: {'; '.join(errors)}")


def fetch_all(
    *,
    raw_dir: Path = DATA_RAW_DIR,
    manifest_path: Path = MANIFEST_PATH,
    annual_years: Iterable[int] = EIA861_ANNUAL_YEARS,
    force: bool = False,
) -> dict:
    """Download EIA-861M, FRED macro CSVs, and EIA-861 annual ZIPs, recording SHA-256 hashes."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    session = _build_session()
    records: list[dict] = []
    skipped_unavailable: list[dict] = []

    def _maybe_fetch(filename: str, urls: list[str], optional: bool = False) -> None:
        dest = raw_dir / filename
        if dest.exists() and not force:
            try:
                validate_downloaded_file(dest)
                print(f"[cache] {filename} ({dest.stat().st_size:,} bytes)", flush=True)
                records.append(
                    {
                        "filename": filename,
                        "url": urls[0],
                        "bytes": dest.stat().st_size,
                        "sha256": sha256_file(dest),
                        "downloaded_utc": "cached_local",
                        "http_status": 200,
                    }
                )
                return
            except ValueError as exc:
                print(f"[invalid cache] {filename}: {exc}; re-fetching", flush=True)
                dest.unlink(missing_ok=True)
        print(f"[fetch] {filename} ...", flush=True)
        try:
            meta = download_with_fallback(urls, dest, session=session)
            print(f"  -> OK ({meta['bytes']:,} bytes) from {meta['url']}", flush=True)
            records.append(meta)
        except RuntimeError as exc:
            if optional:
                print(f"  -> SKIP optional: {exc}", flush=True)
                skipped_unavailable.append({"filename": filename, "reason": str(exc)})
            else:
                raise

    # 1. EIA-861M monthly state sales/revenue/price Excel
    _maybe_fetch("eia861m_sales_revenue.xlsx", [EIA861M_XLSX_URL], optional=False)

    # 2. FRED direct CSV series (CPI-U & Henry Hub natural gas)
    for filename, urls in FRED_CSV_URLS.items():
        url_list = [urls] if isinstance(urls, str) else list(urls)
        _maybe_fetch(filename, url_list, optional=False)

    # 3. EIA-861 annual utility ZIPs (latest year marked optional in case not yet published)
    year_list = list(annual_years)
    latest_year = max(year_list) if year_list else None
    for year in year_list:
        candidate_urls = [tmpl.format(year=year) for tmpl in EIA861_ANNUAL_ZIP_URLS]
        _maybe_fetch(
            f"f861{year}.zip",
            candidate_urls,
            optional=(year == latest_year),
        )

    manifest = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "files": records,
        "unavailable_optional": skipped_unavailable,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest
