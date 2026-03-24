from __future__ import annotations

import os
from typing import Dict, Optional


def load_env_file(path: Optional[str]) -> Dict[str, str]:
    values: Dict[str, str] = {}
    print("PWD:", os.getcwd())
    if not path:
        return values
    try:
        if not os.path.isfile(path):
            return values
    except OSError:
        return values
    with open(path, "r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("\"")
    return values


def apply_env(values: Dict[str, str]) -> None:
    for key, value in values.items():
        if not key or not value:
            continue
        # Override only if unset or empty so local env can still win.
        if key not in os.environ or os.environ.get(key, "") == "":
            os.environ[key] = value
