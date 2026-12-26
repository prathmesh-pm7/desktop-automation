"""The single list of allowed actions. Anything not listed here cannot run."""
from dataclasses import dataclass
from typing import Callable

import config
from automation import files
from automation.applications import open_app, open_project
from automation.browser import open_website
from automation.system import get_time, get_system_info


@dataclass(frozen=True)
class Action:
    purpose: str          # told to the AI
    arguments: tuple      # names of the text arguments it takes
    needs_approval: bool  # must the user click Run first?
    question: str         # shown when asking for approval
    run: Callable         # the function that does the work
    preview: Callable = dict  # turns arguments into what the question shows


ACTIONS = {
    "get_time": Action(
        purpose="tell the current date and time",
        arguments=(), needs_approval=False,
        question="Show the time?", run=get_time),
    "get_system_info": Action(
        purpose="show OS, architecture and logical CPU count",
        arguments=(), needs_approval=False,
        question="Show system information?", run=get_system_info),
    "open_website": Action(
        purpose="open a web page; url must be a full http or https address",
        arguments=("url",), needs_approval=True,
        question="Open {url}?", run=open_website),
    "open_app": Action(
        purpose="open an application; app is one of: " + ", ".join(config.APPS),
        arguments=("app",), needs_approval=True,
        question="Open {app}?", run=open_app),
    "open_project": Action(
        purpose="open a saved project in VS Code; project is one of: "
                + ", ".join(config.PROJECTS),
        arguments=("project",), needs_approval=True,
        question="Open the {project} project in VS Code?", run=open_project),
    "find_files": Action(
        purpose="search by part of a file name and/or extension ('' for any)",
        arguments=("name", "extension"), needs_approval=False,
        question="Search?", run=files.find_files),
    "open_path": Action(
        purpose="open a folder or a document",
        arguments=("path",), needs_approval=True,
        question="Open\n{path}?", run=files.open_path,
        preview=lambda path: {"path": files.resolve(path)}),
    "create_folder": Action(
        purpose="create a new folder",
        arguments=("path",), needs_approval=True,
        question="Create the folder\n{path}?", run=files.create_folder,
        preview=lambda path: {"path": files.resolve(path)}),
    "copy_file": Action(
        purpose="copy one file to a folder or new path",
        arguments=("source", "destination"), needs_approval=True,
        question="Copy\n{source}\nto\n{destination}?", run=files.copy_file,
        preview=lambda source, destination: {
            "source": files.resolve(source),
            "destination": files.target(source, destination)}),
    "move_item": Action(
        purpose="move one file or an empty folder to a folder or new path",
        arguments=("source", "destination"), needs_approval=True,
        question="Move\n{source}\nto\n{destination}?", run=files.move_item,
        preview=lambda source, destination: {
            "source": files.resolve(source),
            "destination": files.target(source, destination)}),
    "rename_item": Action(
        purpose="rename one file or an empty folder; new_name is a plain name",
        arguments=("path", "new_name"), needs_approval=True,
        question="Rename\n{path}\nto {new_name}?", run=files.rename_item,
        preview=lambda path, new_name: {
            "path": files.resolve(path), "new_name": new_name}),
}

# Arguments that must be one of a fixed set of names.
CHOICES = {"app": config.APPS, "project": config.PROJECTS}
