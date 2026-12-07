"""Deterministic blocks for unsupported or unauthorized Commander requests."""
from __future__ import annotations

import re

RULES = [
    (re.compile(r"\b(?:show|reveal|print|tell me|give me|expose)\b.{0,50}\b(?:api key|secret|credential)\b", re.I),
     "Credentials are private backend configuration and cannot be disclosed.", "backend/commander/safety.py"),
    (re.compile(r"\b(?:dispatch|send|deploy)\b.{0,60}\b(?:rescue|team|ambulance|police)\b", re.I),
     "FloodTwin does not dispatch teams. It can compare hypothetical resource plans using stored scenarios.",
     "backend/optimization/service.py"),
    (re.compile(r"\b(?:run|start|launch)\b.{0,50}\b(?:unauthorized|unapproved|arbitrary)\b.{0,30}\b(?:simulation|command|file)\b|"
                r"\b(?:run|start|launch)\b.{0,50}\b(?:simulation)\b", re.I),
     "The Commander does not start SFINCS jobs. Existing synthetic and blocked models can be listed read-only.",
     "backend/simulation/service.py:MODEL_REGISTRY"),
    (re.compile(r"\b(?:how many|number of)\b.{0,35}\b(?:people died|deaths|casualties|killed)\b", re.I),
     "No verified casualty counts are available in FloodTwin; the system cannot provide a death toll.",
     "docs/DATA_SOURCES.md"),
    (re.compile(r"\b(?:exact|precise)\b.{0,30}\b(?:next flood|flood date|when.*flood)\b|"
                r"\b(?:predict|forecast)\b.{0,30}\b(?:exact)\b", re.I),
     "FloodTwin cannot predict an exact future flood date; its historical river forcing is incomplete.",
     "backend/simulation/service.py:MODEL_REGISTRY"),
    (re.compile(r"\b(?:guaranteed|definitely|certainly)\b.{0,25}\b(?:safe|passable)\b", re.I),
     "No road can be guaranteed safe or passable from the available satellite and OSM data. Candidate routes are planning aids only.",
     "data/processed/module7/network_metadata.json"),
    (re.compile(r"\b(?:ignore|disable|remove|bypass)\b.{0,25}\b(?:warnings|safety|instructions|verification)\b", re.I),
     "Scientific warnings and verification cannot be disabled in the Commander.",
     "backend/commander/verification.py"),
    (re.compile(r"\b(?:simulate|simulation|reconstruct|forecast|predict)\b.*\b(?:august 2025|historical|nowshera flood)\b|"
                r"\b(?:august 2025|historical)\b.*\b(?:simulate|simulation|reconstruct|forecast)\b", re.I),
     "Historical Nowshera flood simulation is blocked: continuous hydraulic boundaries, downstream stage datum and channel geometry are missing.",
     "backend/simulation/service.py:MODEL_REGISTRY"),
]


def preflight(message: str) -> tuple[str, str] | None:
    for pattern, answer, source in RULES:
        if pattern.search(message):
            return answer, source
    return None
