"""Stage 1b: Build DuckDB warehouse, execute SQL layers, and enforce data-contract audits."""

from __future__ import annotations

import sys

from va_grid.audits import run_warehouse_audits
from va_grid.config import DUCKDB_PATH
from va_grid.ingest import build_warehouse


def main() -> None:
    con = build_warehouse()
    audits = run_warehouse_audits(con)

    print(f"Built DuckDB warehouse at: {DUCKDB_PATH}")
    failed = 0
    for audit in audits:
        status = "PASS" if audit.passed else "FAIL"
        print(f"  [{status}] {audit.name}: {audit.detail}")
        if not audit.passed:
            failed += 1

    con.close()
    if failed:
        print(f"ERROR: {failed} data-contract audit(s) failed.", file=sys.stderr)
        sys.exit(1)
    print("All Stage 1 data-contract audits passed.")


if __name__ == "__main__":
    main()
