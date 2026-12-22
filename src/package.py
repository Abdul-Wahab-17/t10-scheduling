import argparse
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent.parent
TOP_FILES = ("README.md", "requirements.txt", "pytest.ini", "DAA-T10-Presentation.pdf")
TOP_DIRS = ("src", "tests", "data", "results", "report")
SKIP_PARTS = {"__pycache__", ".pytest_cache", ".venv", "scratch", ".git", "dist"}


def collect(root):
    files = [root / f for f in TOP_FILES]
    for d in TOP_DIRS:
        files += sorted(p for p in (root / d).rglob("*") if p.is_file() and not SKIP_PARTS & set(p.relative_to(root).parts))
    return files


def build(group, allow_missing_report=False, root=ROOT, out_dir=None):
    root = Path(root)
    missing = [f for f in TOP_FILES if not (root / f).exists()]
    reports = list((root / "report").glob("*.pdf")) if (root / "report").exists() else []
    if missing:
        raise SystemExit(f"missing required files: {missing}")
    if not reports and not allow_missing_report:
        raise SystemExit("report/ has no PDF, pass --allow-missing-report to package without it")
    out_dir = Path(out_dir) if out_dir else root / "dist"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"CS251_Project_{group}_T10.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in collect(root):
            z.write(f, f.relative_to(root))
    return target, bool(reports)


def main(argv=None):
    p = argparse.ArgumentParser(prog="package")
    p.add_argument("--group", required=True)
    p.add_argument("--allow-missing-report", action="store_true")
    args = p.parse_args(argv)
    target, has_report = build(args.group, args.allow_missing_report)
    print(f"wrote {target}" + ("" if has_report else " (WITHOUT report PDF)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
