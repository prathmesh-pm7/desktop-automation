"""Decides what may run without asking you."""
from core.registry import ACTIONS


def needs_approval(name):
    return ACTIONS[name].needs_approval
