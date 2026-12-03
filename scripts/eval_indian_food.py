"""Accuracy check for Indian food: run common meals through the real analyzer.

    .venv/bin/python -m scripts.eval_indian_food            # all dishes
    .venv/bin/python -m scripts.eval_indian_food poha dosa  # only dishes whose key matches
    .venv/bin/python -m scripts.eval_indian_food --verified # only dishes with a checked source

Uses ANTHROPIC_API_KEY / ANTHROPIC_MODEL from .env and calls Claude directly (one call per
dish, roughly $0.01 each on Sonnet). It does not touch Supabase or anyone's daily scan count.

Reference values live in scripts/eval_dishes.csv, one row per dish:

    key          short id; also the photo name, scripts/eval_photos/<key>.jpg
    description  what the user would type (Hindi/Hinglish welcome)
    ref_kcal     reference calories for that whole portion
    grams        weight of the portion, if you weighed or calculated it (optional)
    source       where ref_kcal came from: estimate | ifct | label | weighed | dietitian
    notes        free text, e.g. the recipe or the IFCT codes used (optional)

Rows marked `estimate` are rough typical figures, not checked against anything. Replace them
over time (IFCT 2017 recipe calculation, a printed label, a weighed meal or a dietitian) and
change `source`. The report shows accuracy for verified rows separately; only quote that.
"""

import base64
import csv
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import anthropic

from backend.config import get_settings
from backend.schemas import AnalyzeIn
from backend.services import ai

HERE = Path(__file__).parent
PHOTOS = HERE / "eval_photos"
DISHES_CSV = HERE / "eval_dishes.csv"
TOLERANCE = 0.20  # within ±20% counts as a hit
SOURCES = {"estimate", "ifct", "label", "weighed", "dietitian"}


@dataclass
class Dish:
    key: str
    description: str
    ref_kcal: int
    grams: int | None
    source: str
    notes: str

    @property
    def verified(self) -> bool:
        return self.source != "estimate"


def load_dishes(path: Path = DISHES_CSV) -> list[Dish]:
    """Read and check the CSV; raises ValueError naming the bad line."""
    dishes, seen = [], set()
    with path.open(newline="", encoding="utf-8") as f:
        for line, row in enumerate(csv.DictReader(f), start=2):
            try:
                key = row["key"].strip()
                dish = Dish(
                    key=key,
                    description=row["description"].strip(),
                    ref_kcal=int(row["ref_kcal"]),
                    grams=int(row["grams"]) if (row.get("grams") or "").strip() else None,
                    source=row["source"].strip().lower(),
                    notes=(row.get("notes") or "").strip(),
                )
            except (KeyError, TypeError, ValueError) as e:
                raise ValueError(f"{path.name} line {line}: {e}") from None
            if not key or not dish.description:
                raise ValueError(f"{path.name} line {line}: key and description are required")
            if key in seen:
                raise ValueError(f"{path.name} line {line}: duplicate key {key!r}")
            if dish.ref_kcal <= 0:
                raise ValueError(f"{path.name} line {line}: ref_kcal must be positive")
            if dish.source not in SOURCES:
                raise ValueError(f"{path.name} line {line}: source must be one of {', '.join(sorted(SOURCES))}")
            seen.add(key)
            dishes.append(dish)
    return dishes


def request_for(dish: Dish) -> AnalyzeIn:
    photo = PHOTOS / f"{dish.key}.jpg"
    if photo.exists():
        data = base64.b64encode(photo.read_bytes()).decode()
        return AnalyzeIn(description=dish.description, image_base64=data, media_type="image/jpeg")
    return AnalyzeIn(description=dish.description)


def summary(label: str, errors: list[float]) -> str:
    if not errors:
        return f"{label}: no results"
    hits = sum(e <= TOLERANCE for e in errors)
    return f"{label}: mean absolute error {sum(errors) / len(errors):.0%} · within ±{TOLERANCE:.0%}: {hits}/{len(errors)}"


def main(args: list[str]) -> int:
    verified_only = "--verified" in args
    filters = [a for a in args if not a.startswith("--")]
    try:
        dishes = load_dishes()
    except ValueError as e:
        print(e)
        return 1
    dishes = [d for d in dishes if (not filters or any(f in d.key for f in filters)) and (d.verified or not verified_only)]
    if not dishes:
        print("No dishes match.")
        return 1

    settings = get_settings()
    if not settings.anthropic_api_key:
        print("ANTHROPIC_API_KEY is not set (.env)")
        return 1
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=60.0, max_retries=2)

    print(f"Model: {settings.anthropic_model} · {len(dishes)} dishes · hit = within ±{TOLERANCE:.0%}\n")
    print(f"{'dish':<22} {'source':<9} {'ref':>5} {'calzy':>6} {'err':>6}  items")

    errors: dict[bool, list[float]] = {True: [], False: []}
    start = time.time()
    for d in dishes:
        try:
            r = ai.analyze(request_for(d), client, settings.anthropic_model)
        except Exception as e:  # keep going; one failure shouldn't stop the run
            print(f"{d.key:<22} {d.source:<9} {d.ref_kcal:>5} {'FAIL':>6}         {getattr(e, 'detail', e)}")
            continue
        err = (r.calories - d.ref_kcal) / d.ref_kcal
        errors[d.verified].append(abs(err))
        parts = ", ".join(f"{i.quantity:g} {i.unit} {i.name}" for i in r.items)
        flag = " " if abs(err) <= TOLERANCE else "!"
        print(f"{d.key:<22} {d.source:<9} {d.ref_kcal:>5} {r.calories:>6} {err:>+6.0%}{flag} {parts}")

    print()
    print(summary("Verified ", errors[True]) + "   <- quote only this")
    if not verified_only:
        print(summary("Estimates", errors[False]) + "   (rough references; regression check only)")
    print(f"{time.time() - start:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
