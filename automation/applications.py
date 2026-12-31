"""Launches only the apps and projects listed in config.py."""
import os
import subprocess

import config
from automation.windows_launch import normal_dll_lookup


def _find(app):
    """Return the first install location that exists."""
    for location in config.APPS[app]:
        path = os.path.expandvars(location)
        if os.path.isfile(path):
            return path
    raise FileNotFoundError(
        f"I couldn't find {app}. Add its full path to APPS in config.py.")


def _launch(command):
    # A list with no shell means nothing is ever read as a command line.
    env = dict(os.environ)
    env.pop("ELECTRON_RUN_AS_NODE", None)  # this would stop VS Code opening
    # The apps don't need assistant or cloud-service credentials. Remove
    # common credential variables as well as Electron's launch-mode override.
    for name in list(env):
        upper = name.upper()
        if (upper.endswith(("_API_KEY", "_TOKEN", "_SECRET", "_PASSWORD", "_PRIVATE_KEY"))
                or upper in {"GH_TOKEN", "GITHUB_TOKEN", "AWS_ACCESS_KEY_ID",
                             "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN",
                             "DATABASE_URL", "DIRECT_URL", "SUPABASE_SERVICE_ROLE_KEY"}):
            env.pop(name, None)
    with normal_dll_lookup():
        subprocess.Popen(command, shell=False, env=env,
                         cwd=os.path.dirname(command[0]) or None)


def open_app(app):
    _launch([_find(app)])
    return f"Asked Windows to open {app}."


def open_project(project):
    folder = config.PROJECTS[project]
    import ntpath
    if not ntpath.isabs(folder) or not ntpath.splitdrive(folder)[0]:
        raise ValueError("Configure an absolute project folder.")
    if not os.path.isdir(folder):
        raise FileNotFoundError(f"The project folder is missing: {folder}")
    _launch([_find("vs code"), folder])
    return f"Asked VS Code to open the {project} project."


def edit_config():
    """Open the owner's configuration explicitly, using the trusted app path."""
    _launch([_find("notepad"), str(config.APP_FOLDER / "config.py")])
