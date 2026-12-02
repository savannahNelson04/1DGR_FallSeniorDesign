"""
Admin weights: the editable weight sets, their saved values, and the change history.

Each set is {"title", "labels": {key: label}, "defaults": {key: whole-number percent}}.
Values are saved to admin_settings.json so they survive a restart. A set only changes
when every weight is a whole number >= 0 and the total is exactly 100.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path


class WeightStore:
    def __init__(self, sets: dict, path):
        self.sets = sets
        self.path = Path(path)
        self.weights = {k: dict(v["defaults"]) for k, v in sets.items()}
        self._log = []
        self._load()

    def _load(self):
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            for key, cur in self.weights.items():
                got = saved.get("weights", {}).get(key, {})
                # Ignore a saved set whose weights no longer match the current ones
                # (e.g. the algorithm's categories changed): the defaults are used instead.
                if set(got) == set(cur) and all(isinstance(v, int) and v >= 0 for v in got.values()) \
                        and sum(got.values()) == 100:
                    self.weights[key] = dict(got)
            self._log = list(saved.get("log", []))
        except (OSError, ValueError, AttributeError):
            pass

    def _write(self):
        self.path.write_text(json.dumps({"weights": self.weights, "log": self._log}, indent=2),
                             encoding="utf-8")

    def get(self, key: str) -> dict:
        return dict(self.weights[key])

    def change_log(self) -> list:
        """Newest first: (when, weight set, weight, 'old% -> new%')."""
        return [(e["when"], e["set"], e["weight"], f'{e["old"]}% → {e["new"]}%')
                for e in reversed(self._log)]

    def save(self, key: str, new: dict):
        """Validate and store a full set of weights. Returns (ok, message)."""
        spec = self.sets[key]
        clean = {}
        for name, label in spec["labels"].items():
            v = new.get(name)
            if isinstance(v, str):
                v = v.strip().rstrip("%").strip()
                v = int(v) if v.isdigit() else None
            if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                return False, f"{label} must be a whole number from 0 to 100."
            clean[name] = v
        total = sum(clean.values())
        if total != 100:
            return False, f"The {spec['title']} weights total {total}%. They must total 100%, so nothing was changed."
        old = self.weights[key]
        changes = [(n, old[n], clean[n]) for n in spec["labels"] if old[n] != clean[n]]
        if not changes:
            return True, "No weights were changed."
        when = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for n, o, nv in reversed(changes):      # stored oldest-first, shown newest-first in weight order
            self._log.append({"when": when, "set": spec["title"], "weight": spec["labels"][n],
                              "old": o, "new": nv})
        self.weights[key] = clean
        self._write()
        return True, "Saved. Match results now use the new weights."
