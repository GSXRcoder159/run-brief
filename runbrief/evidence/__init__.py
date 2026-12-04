"""Deterministic evidence layer. Never reads evaluation/oracle/, evaluation/heldout/ or score.json."""

from runbrief.evidence.engine import build, main

__all__ = ["build", "main"]
