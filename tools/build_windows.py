"""Build and check an unsigned portable Windows candidate in a clean checkout."""
from importlib import metadata
import platform
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
OUTPUT = DIST / "Iris"
DOCS = ("README.md", "PRIVACY.md", "TERMS.md", "RELEASE.md",
        ".env.example", "settings.example.json")


def copy_inventory():
    """Document installed dependencies and preserve available license notices."""
    inventory = OUTPUT / "third-party-notices"
    inventory.mkdir()
    lines = [f"Python {platform.python_version()}"]
    for dist in sorted(metadata.distributions(), key=lambda d: d.metadata["Name"].lower()):
        name = dist.metadata["Name"]
        folder_name = "".join(c for c in name if c.isalnum() or c in "-_.")
        lines.append(f"{name}=={dist.version}")
        for entry in dist.files or ():
            # Only installed distribution license/notice files, not arbitrary
            # project files or environment data.
            leaf = entry.name.upper()
            in_metadata = any(part.endswith(".dist-info") for part in entry.parts)
            if not in_metadata or not (leaf.startswith(("LICENSE", "COPYING", "NOTICE"))
                                        or "licenses" in entry.parts):
                continue
            source = dist.locate_file(entry)
            if not source.is_file():
                continue
            dest = inventory / folder_name / entry.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            # Preserve duplicate basename licenses by using numbered targets.
            if dest.exists():
                dest = dest.with_name(f"{sum(1 for _ in dest.parent.iterdir())}-{dest.name}")
            shutil.copyfile(source, dest)
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if python_license.is_file():
        shutil.copyfile(python_license, inventory / "Python-LICENSE.txt")
    for candidate in (Path(sys.base_prefix) / "tcl").glob("*/license.terms"):
        shutil.copyfile(candidate, inventory / f"{candidate.parent.name}-license.terms")
    (inventory / "build-dependencies.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    if sys.platform != "win32" or platform.machine().lower() not in {"amd64", "x86_64"}:
        raise SystemExit("Build on a Windows x64 computer with Python 3.12.")
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("Use Python 3.12 x64 for the supported candidate.")
    if OUTPUT.exists() or (ROOT / "build").exists() or (DIST / "Iris-Windows-x64-test.zip").exists():
        raise SystemExit("Use a fresh checkout/output directory; existing builds are not replaced.")
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--onedir", "--windowed", "--name", "Iris",
         "--add-data", "PRIVACY.md:.", "--add-data", "TERMS.md:.",
         "main.py"], cwd=ROOT, check=True,
    )
    for name in DOCS:
        shutil.copyfile(ROOT / name, OUTPUT / name)
    copy_inventory()
    # No key, external API call, real file action or persistent history required.
    subprocess.run([str(OUTPUT / "Iris.exe"), "--release-check"],
                   cwd=OUTPUT, check=True, timeout=60)
    # Package only this known clean build. Refuse private data if present.
    for file in OUTPUT.rglob("*"):
        name = file.name.lower()
        if (name == ".env" or (name.startswith(".env.") and name != ".env.example")
                or name in {"settings.local.json", "chat.txt"} or "logs" in file.parts[len(OUTPUT.parts):]):
            raise RuntimeError("Private configuration or history found in package")
    archive = DIST / "Iris-Windows-x64-test.zip"
    with ZipFile(archive, "x", compression=ZIP_DEFLATED) as zip_file:
        for file in sorted(OUTPUT.rglob("*")):
            if file.is_file():
                zip_file.write(file, file.relative_to(DIST))
    print(f"Created {archive.name}; unsigned test candidate")


if __name__ == "__main__":
    main()
