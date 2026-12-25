"""Build and audit a deterministic, source-only ZIP with an exact manifest."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
from urllib.parse import urlsplit, unquote
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
from stat import S_IFREG

from energyforecast import __version__
from energyforecast.dataset import canonical

MANIFEST = "SOURCE-MANIFEST.json"
ROOT_FILES = {"README.md", ".gitignore", "Dockerfile", ".dockerignore"}
SOURCE_DIRS = {".github", "energyforecast", "tests", "scripts", "docs", "native"}
SUFFIXES = {".py", ".md", ".json", ".svg", ".html", ".css", ".js", ".cpp", ".yml", ".yaml", ".png", ".webm", ".mp4"}
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_TOTAL_BYTES = 40 * 1024 * 1024
MAX_FILES = 500
LINK = re.compile(r"\]\(([^)\s]+)\)")


def allowed(name):
    parts = name.split("/")
    if (not re.fullmatch(r"[A-Za-z0-9_.\-/]+", name)
            or any(p in ("", ".", "..", "__pycache__") for p in parts)):
        return False
    return (name in ROOT_FILES or
            len(parts) > 1 and parts[0] in SOURCE_DIRS and
            not any(p.startswith(".") for p in parts[1:]) and PurePosixPath(name).suffix in SUFFIXES)


def collect(root):
    root = Path(root).resolve()
    files = {}
    for name in sorted(ROOT_FILES):
        p = root / name
        if p.is_symlink() or not p.is_file():
            raise ValueError(f"Missing source file: {name}")
        files[name] = p.read_bytes()
    for directory in sorted(SOURCE_DIRS):
        top = root / directory
        if top.is_symlink() or not top.is_dir():
            raise ValueError(f"Missing source directory: {directory}")
        for p in sorted(top.rglob("*")):
            name = p.relative_to(root).as_posix()
            if "__pycache__" in p.relative_to(root).parts:
                continue
            if p.is_symlink():
                raise ValueError(f"Refusing symlink: {name}")
            if p.is_dir():
                continue
            if not p.is_file() or not allowed(name):
                raise ValueError(f"Unexpected source file: {name}")
            if p.stat().st_size > MAX_FILE_BYTES:
                raise ValueError("Oversized source file")
            files[name] = p.read_bytes()
    validate(files)
    return files


def validate(files):
    if not ROOT_FILES <= files.keys() or not 0 < len(files) <= MAX_FILES:
        raise ValueError("Incomplete or excessive source inventory")
    if not all(any(name.startswith(d+"/") for name in files) for d in SOURCE_DIRS):
        raise ValueError("Missing source directory")
    if (any(not allowed(name) or len(data) > MAX_FILE_BYTES for name, data in files.items())
            or sum(map(len, files.values())) > MAX_TOTAL_BYTES):
        raise ValueError("Invalid or excessive source inventory")
    for name, data in files.items():
        if not name.endswith(".md"):
            continue
        for target in LINK.findall(data.decode("utf-8")):
            url = urlsplit(target)
            if url.scheme or url.netloc or not url.path:
                continue
            # Resolve relative links within the archived source.
            parts = list(PurePosixPath(name).parent.parts)
            for part in unquote(url.path).split("/"):
                if part == "..":
                    if not parts:
                        raise ValueError(f"Escaping guide link in {name}")
                    parts.pop()
                elif part not in ("", "."):
                    parts.append(part)
            destination = "/".join(parts)
            if destination not in files and not any(p.startswith(destination+"/") for p in files):
                raise ValueError(f"Broken source link: {name}: {target}")


def manifest(files):
    return {"schema_version": 1, "name": "EnergyForecast-AI", "version": __version__,
            "files": {name: {"bytes": len(data), "sha256": sha256(data).hexdigest()}
                      for name, data in sorted(files.items())}}


def build(root, output):
    files = collect(root)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Refuse replacement of a source input by an output archive.
    if output.resolve() in {(Path(root).resolve()/p) for p in files}:
        raise ValueError("Output would overwrite a source input")
    with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in sorted({**files, MANIFEST: canonical(manifest(files))}.items()):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (S_IFREG | 0o644) << 16
            z.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    return verify(output)


def verify(path):
    with ZipFile(path) as z:
        entries = z.infolist()
        names = [entry.filename for entry in entries]
        if (len(entries) > MAX_FILES+1 or len(set(names)) != len(names)
                or names.count(MANIFEST) != 1 or any(n != MANIFEST and not allowed(n) for n in names)):
            raise ValueError("Unsafe or duplicate ZIP member")
        if (any(e.is_dir() or e.file_size > MAX_FILE_BYTES or e.flag_bits & 1
                or ((e.external_attr >> 16) & 0o170000) != S_IFREG for e in entries)
                or sum(e.file_size for e in entries) > MAX_TOTAL_BYTES+MAX_FILE_BYTES):
            raise ValueError("Unsupported or excessive ZIP members")
        raw = z.read(MANIFEST)
        files = {n: z.read(n) for n in names if n != MANIFEST}
        validate(files)
        expected = manifest(files)
        if raw != canonical(expected):
            raise ValueError("Source manifest mismatch")
    return {"version": expected["version"], "files": len(files),
            "sha256": sha256(Path(path).read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build_parser = sub.add_parser("build")
    build_parser.add_argument("--root", type=Path, default=Path("."))
    build_parser.add_argument("--output", type=Path, required=True)
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    info = build(args.root, args.output) if args.command == "build" else verify(args.archive)
    print(canonical(info).decode(), end="")


if __name__ == "__main__":
    main()
