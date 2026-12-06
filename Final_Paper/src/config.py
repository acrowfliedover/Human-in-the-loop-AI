"""Load the YAML config and resolve paths relative to the project root."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "experiment.yaml"


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    cfg_path = Path(path) if path else DEFAULT_CONFIG
    with open(cfg_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def project_path(rel: str | Path) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else ROOT / p


def slug(name: str) -> str:
    """File-name form of a game name: 'Far Cry 5' -> 'far_cry_5'."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def raw_file(cfg: dict[str, Any], game_name: str, review_type: str, suffix: str = ".jsonl") -> Path:
    """data/raw/<game slug>_<positive|negative><suffix>"""
    return project_path(cfg["paths"]["raw_dir"]) / f"{slug(game_name)}_{review_type}{suffix}"


def pick_games(cfg: dict[str, Any], wanted: list[str] | None = None,
               all_games: bool = False, default_all: bool = False) -> list[dict[str, Any]]:
    """Games from the config's `games` list, chosen by name, slug or appid.

    With nothing chosen: every game if default_all, else the config's single `game`.
    """
    listed = cfg.get("games") or [cfg["game"]]
    if all_games or (not wanted and default_all):
        return listed
    if not wanted:
        return [cfg["game"]]
    out: list[dict[str, Any]] = []
    for w in wanted:
        hits = [g for g in listed if str(w) in (g["name"], slug(g["name"]), str(g["appid"]))]
        if not hits:
            raise SystemExit(f"{w!r} is not in the config's games list. Add it there first.")
        out.extend(h for h in hits if h not in out)
    return out

