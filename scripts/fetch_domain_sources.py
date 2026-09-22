"""Download public inputs for the Kestrel domain dataset (Python 3.11+, stdlib).

Only the named dataset hosts are contacted; listed websites are never visited.
Existing completed downloads are verified and reused. Use a new --output folder
for a fresh snapshot. Raw inputs are intentionally excluded from Git.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import ssl
import subprocess
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit, urlunsplit
from email.parser import Parser
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch(output: Path, name: str, url: str, manifest: dict) -> Path:
    path = output / name
    if name in manifest["files"] and path.exists():
        if sha256(path) != manifest["files"][name]["sha256"]:
            raise ValueError(f"Cached input changed: {path}")
        print(f"Reusing {name}", flush=True)
        return path
    partial = path.with_suffix(path.suffix + ".partial")
    for attempt in range(3):
        try:
            print(f"Downloading {name}: {url}", flush=True)
            request = urllib.request.Request(url, headers={"User-Agent": "Kestrel-Capstone-Dataset/1.0"})
            try:
                with urllib.request.urlopen(request, timeout=60) as response, partial.open("wb") as target:
                    shutil.copyfileobj(response, target, length=1024 * 1024)
                    resolved_url, headers = response.url, response.headers
            except urllib.error.URLError as error:
                # Windows curl uses Schannel, which can resolve intermediate CA
                # certificates that Python/OpenSSL cannot. Never disable TLS checks.
                if not isinstance(error.reason, ssl.SSLCertVerificationError) or not shutil.which("curl"):
                    raise
                headers_path = output / (name + ".headers")
                completed = subprocess.run([
                    "curl", "--fail", "--location", "--silent", "--show-error",
                    "--proto", "=https", "--proto-redir", "=https", "--max-time", "300",
                    "--output", str(partial), "--dump-header", str(headers_path),
                    "--write-out", "%{url_effective}", url,
                ], check=True, capture_output=True, text=True)
                resolved_url = completed.stdout.strip()
                block = headers_path.read_text(encoding="iso-8859-1").strip().split("\n\n")[-1]
                headers = Parser().parsestr(block.partition("\n")[2])
            resolved_parts = urlsplit(resolved_url)
            metadata = {
                "url": url,
                # Public download services can redirect to temporary signed URLs.
                # Keep the stable original URL and omit ephemeral query credentials.
                "resolved_url": urlunsplit(resolved_parts._replace(query="", fragment="")),
                "resolved_url_query_omitted": bool(resolved_parts.query),
                "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                "last_modified": headers.get("Last-Modified"),
                "etag": headers.get("ETag"),
            }
            length = headers.get("Content-Length")
            if length and partial.stat().st_size != int(length):
                raise ValueError(f"Incomplete download: {name}")
            partial.replace(path)
            metadata.update(bytes=path.stat().st_size, sha256=sha256(path))
            manifest["files"][name] = metadata
            (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            print(f"Saved {name}: {metadata['bytes']:,} bytes", flush=True)
            return path
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2)
    raise RuntimeError("Unreachable")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/raw/domain-sources-v1")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {"files": {}}
    id_path = fetch(output, "tranco-id.txt", "https://tranco-list.eu/top-1m-id", manifest)
    list_id = id_path.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[A-Z0-9]+", list_id):
        raise ValueError("Unexpected Tranco list ID")
    # Pin the archive to the ID, rather than racing two 'latest' endpoints.
    fetch(output, "tranco.csv", f"https://tranco-list.eu/download/{list_id}/1000000", manifest)
    fetch(output, "tranco-list.html", f"https://tranco-list.eu/list/{list_id}", manifest)
    fetch(output, "curlie.tar.gz", "https://curlie.org/directory-dl", manifest)
    fetch(output, "ut1.tar.gz", "https://dsi.ut-capitole.fr/blacklists/download/blacklists.tar.gz", manifest)
    fetch(output, "public_suffix_list.dat", "https://publicsuffix.org/list/public_suffix_list.dat", manifest)
    fetch(output, "curlie-language-mapping.json.gz", "https://ndownloader.figshare.com/files/34491215", manifest)
    fetch(output, "homepage2vec-metadata.json", "https://api.figshare.com/v2/articles/19406693/versions/5", manifest)
    for name, url in {
        "curlie-license.html": "https://curlie.org/docs/en/license.html",
        "curlie-download.html": "https://curlie.org/docs/en/rdf.html",
        "ut1-categories.html": "https://dsi.ut-capitole.fr/blacklists/index_en.php",
        "ut1-license.pdf": "https://dsi.ut-capitole.fr/blacklists/download/LICENSE.pdf",
        "tranco-attribution.html": "https://tranco-list.eu/",
    }.items():
        fetch(output, name, url, manifest)


if __name__ == "__main__":
    main()
