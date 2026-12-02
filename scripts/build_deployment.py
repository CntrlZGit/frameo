"""Build a source-only deployment ZIP from tracked, allowlisted files."""
import argparse
import subprocess
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = {"main.py", "pyproject.toml", "requirements.txt", "README.md"}
PUBLIC_DIRS = {"assets", "css", "js"}
PUBLIC_SUFFIXES = {".html", ".css", ".js", ".svg", ".png", ".jpg", ".jpeg",
                   ".webp", ".ico", ".woff", ".woff2", ".ttf"}


def allowed(name):
    path = PurePosixPath(name)
    if any(part.startswith(".") or part == "__pycache__" for part in path.parts):
        return False
    if name in ROOT_FILES or name == "frontend/index.html":
        return True
    if path.parts[:2] == ("src", "frameo"):
        return path.suffix == ".py"
    return (len(path.parts) >= 3 and path.parts[0] == "frontend"
            and path.parts[1] in PUBLIC_DIRS and path.suffix.lower() in PUBLIC_SUFFIXES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "frameo-enzonic.zip")
    args = parser.parse_args()
    output = args.output.resolve()
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    names = sorted(name for name in tracked.decode("utf-8").split("\0") if name and allowed(name))
    required = ROOT_FILES | {"frontend/index.html", "src/frameo/api/app.py"}
    if not required.issubset(names):
        raise SystemExit("Required deployment files are missing.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for name in names:
            source = ROOT / name
            if source.is_symlink() or not source.is_file() or not source.resolve().is_relative_to(ROOT):
                raise SystemExit(f"Unsafe deployment source: {name}")
            archive.write(source, name)
    print(f"Created {output} ({len(names)} files). Catalog and secrets are excluded.")


if __name__ == "__main__":
    main()
