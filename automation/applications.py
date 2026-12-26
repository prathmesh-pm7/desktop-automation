"""Launches only the apps and projects listed in config.py."""
import os
import subprocess

import config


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
    env.pop("GROQ_API_KEY", None)
    subprocess.Popen(command, shell=False, env=env)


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
