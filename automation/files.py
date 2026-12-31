"""File actions, limited to approved folders. Nothing is overwritten or deleted."""
import os
import stat
import threading
from pathlib import Path

import config
from automation.windows_launch import normal_dll_lookup

cancel = threading.Event()  # set by the Stop button

RESERVED = {"con", "prn", "aux", "nul", "conin$", "conout$"} | {
    f"{p}{n}" for p in ("com", "lpt") for n in "123456789¹²³"}


class FileError(Exception):
    pass


class Report(str):
    """Text shown to you, with a separate summary that is safe to send to Groq."""

    def __new__(cls, shown, summary):
        report = super().__new__(cls, shown)
        report.summary = summary
        return report


# --- path safety -------------------------------------------------------------
def _roots():
    roots = [Path(folder).expanduser() for folder in config.APPROVED_FOLDERS]
    if not roots or any(not folder.is_absolute() or not folder.is_dir() for folder in roots):
        raise FileError("Set ASSISTANT_ROOT to an existing absolute folder in .env first")
    if any(_link(item) for folder in roots for item in (folder, *folder.parents)):
        raise FileError("Choose a folder without links or reparse points")
    resolved = [folder.resolve() for folder in roots]
    if any(root == Path(root.anchor) or _inside(root, Path(config.APP_FOLDER).resolve())
           or any(_protected_name(part) for part in root.parts) for root in resolved):
        raise FileError("Choose a narrower folder outside the assistant installation")
    return resolved


def _inside(path, folder):
    return path == folder or path.is_relative_to(folder)

def _protected_name(name):
    lower = name.casefold()
    return (lower == ".git" or lower.startswith(".env")
            or lower in {"settings.local.json", ".ssh", ".aws", ".azure",
                         ".kube", ".gnupg", ".git-credentials", ".npmrc",
                         ".pypirc", ".netrc", "_netrc", "credentials.json",
                         "secrets.json", "id_rsa", "id_ed25519", "id_ecdsa"}
            or lower.startswith(("client_secret", "credentials."))
            or Path(name).suffix.casefold() in {".pem", ".key", ".pfx", ".p12"})


def _link(path):
    # lstat checks the object itself; include all Windows reparse points, not
    # just symbolic links and junctions. Hard links have no canonical target.
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return (stat.S_ISLNK(info.st_mode)
            or bool(getattr(info, "st_file_attributes", 0)
                    & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))
            or (stat.S_ISREG(info.st_mode) and info.st_nlink > 1))


def resolve(text):
    """Turn a typed path into a full one, or refuse it."""
    if (len(text) > 250 or (text and not text.isprintable())
            or text.startswith(("\\\\", "//"))):
        raise FileError("that path isn't allowed")
    typed = Path(text)
    # Reject drive-relative and rooted-without-drive Windows forms. They
    # depend on ambient current-directory state rather than the chosen root.
    if os.name == "nt" and typed.anchor and not typed.is_absolute():
        raise FileError("use a full absolute path or a relative path")
    for part in typed.parts[1 if typed.anchor else 0:]:
        # Windows treats these specially, so they could disguise a target.
        if part != ".." and (any(c in part for c in ':*?"<>|') or part.endswith((".", " "))
                             or part.split(".")[0].rstrip().casefold() in RESERVED):
            raise FileError(f"'{part}' is not an allowed name")
    roots = _roots()
    if any(_protected_name(part) for part in typed.parts):
        raise FileError("secret and Git files are protected")
    candidate = roots[0] / typed
    # Reject links/junctions rather than opening an indirection.
    if any(_link(item) for item in (candidate, *candidate.parents)):
        raise FileError("links, hard links and reparse points aren't allowed")
    path = candidate.resolve()
    if not any(_inside(path, root) for root in roots):
        raise FileError("that is outside your approved folders")
    if _inside(path, Path(config.APP_FOLDER).resolve()):
        raise FileError("the assistant's own folder is protected")
    if any(_protected_name(p) for p in path.parts):
        raise FileError("secret and Git files are protected")
    return path


def _existing(text):
    path = resolve(text)
    if not path.exists():
        raise FileError(f"not found: {path}")
    return path


def _movable(text):
    path = _existing(text)
    if path in _roots() or _inside(Path(config.APP_FOLDER).resolve(), path):
        raise FileError("that folder can't be moved or renamed")
    # A populated folder might contain private credentials, Git metadata or
    # other protected files; refuse moving the whole tree.
    if path.is_dir() and next(path.iterdir(), None) is not None:
        raise FileError("Only files or empty folders may be moved or renamed")
    return path


def _free(path):
    if os.path.lexists(path):
        raise FileError(f"already exists, so I left it alone: {path}")
    if not path.parent.is_dir():
        raise FileError(f"the folder doesn't exist: {path.parent}")
    return path


def target(source, destination):
    """Where a copy or move will land: inside the destination if it's a folder."""
    path = resolve(destination)
    if path.is_dir():
        path = resolve(str(path / resolve(source).name))
    return path


def check_name(name):
    if (name in ("", ".", "..") or len(name) > 250 or not name.isprintable()
            or name.endswith((".", " ")) or name.split(".")[0].rstrip().casefold() in RESERVED
            or _protected_name(name) or any(c in name for c in '\\/:*?"<>|')):
        raise FileError("the new name must be a safe, plain file or folder name")


# --- actions -----------------------------------------------------------------
def find_files(name, extension):
    wanted = name.casefold()
    suffix = extension.lstrip("*.").casefold()
    suffix = f".{suffix}" if suffix else ""
    protected = Path(config.APP_FOLDER).resolve()
    roots = _roots()
    found, limit = [], config.MAX_RESULTS
    for root in roots:
        for folder, subfolders, names in os.walk(root):
            if cancel.is_set() or len(found) >= limit:
                break
            subfolders[:] = sorted(
                d for d in subfolders
                if d.lower() not in config.SKIP_FOLDERS
                and not _protected_name(d)
                and not _inside(Path(folder, d).resolve(), protected)
                and not _link(Path(folder, d)))
            for item in sorted(names):
                lower = item.casefold()
                if (wanted in lower and lower.endswith(suffix)
                        and not _protected_name(item) and len(found) < limit):
                    full = Path(folder, item)
                    if _link(full):
                        continue
                    found.append(str(full.relative_to(root))
                                 if root == roots[0] else str(full))
    if cancel.is_set():
        note = "Search stopped. "
    elif len(found) >= limit:
        note = f"Showing the first {limit}. "
    else:
        note = ""
    summary = f"find_files: {len(found)} found (names are shown to the user only)"
    listing = "".join(f"\n{item}" for item in found)
    return Report(f"{note}Found {len(found)} file(s).{listing}", summary)


def open_path(path):
    full = _existing(path)
    if full.is_file() and full.suffix.lower() not in config.OPENABLE:
        raise FileError(f"I don't open {full.suffix or 'that kind of'} files")
    with normal_dll_lookup():
        os.startfile(full)
    return Report(f"Asked Windows to open {full}", "open_path: requested")


def create_folder(path):
    full = _free(resolve(path))
    full.mkdir()
    return Report(f"Created {full}", "create_folder: done")


def copy_file(source, destination, *, exact_destination=None):
    start = _existing(source)
    if not start.is_file():
        raise FileError("I can only copy single files for now")
    # Approval dispatch supplies the absolute target it displayed. It must
    # never acquire "copy into a directory" meaning after approval.
    end = _free(resolve(exact_destination) if exact_destination is not None
                else target(source, destination))
    complete = False
    with open(start, "rb") as reader, open(end, "xb") as writer:  # x: never replace
        try:
            while not cancel.is_set():
                block = reader.read(1024 * 1024)
                if not block:
                    complete = True
                    break
                writer.write(block)
        finally:
            if not complete:
                writer.close()
                end.unlink()  # remove only the half-made copy we created
    if not complete:
        return Report("Copy stopped.", "copy_file: stopped by the user")
    return Report(f"Copied to {end}", "copy_file: done")


def _rename(start, end):
    _free(end)
    try:
        os.rename(start, end)  # on Windows this also refuses to replace
    except OSError as error:
        raise FileError(f"Windows couldn't do it: {error.strerror}")


def move_item(source, destination, *, exact_destination=None):
    start = _movable(source)
    end = (resolve(exact_destination) if exact_destination is not None
           else target(source, destination))
    _rename(start, end)
    return Report(f"Moved to {end}", "move_item: done")


def rename_item(path, new_name):
    check_name(new_name)
    start = _movable(path)
    end = resolve(str(start.parent / new_name))
    _rename(start, end)
    return Report(f"Renamed to {end}", "rename_item: done")
