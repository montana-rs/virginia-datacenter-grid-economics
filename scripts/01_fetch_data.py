"""Stage 1a: Fetch official public EIA and FRED datasets with SHA-256 manifest."""

from __future__ import annotations

import argparse

from va_grid.fetch import fetch_all


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch public EIA and FRED raw files.")
    parser.add_argument("--force", action="store_true", help="Re-download even if cached locally.")
    args = parser.parse_args()

    manifest = fetch_all(force=args.force)
    print(f"Downloaded/verified {len(manifest['files'])} files:")
    for item in manifest["files"]:
        print(f"  - {item['filename']} ({item['bytes']:,} bytes, sha256={item['sha256'][:12]}...)")
    if manifest["unavailable_optional"]:
        print("Optional files not yet published:")
        for item in manifest["unavailable_optional"]:
            print(f"  - {item['filename']}: {item['reason']}")


if __name__ == "__main__":
    main()
