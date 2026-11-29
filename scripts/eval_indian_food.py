"""Accuracy check for Indian food: run 30 common meals through the real analyzer.

    .venv/bin/python -m scripts.eval_indian_food            # all dishes
    .venv/bin/python -m scripts.eval_indian_food poha dosa  # only dishes whose key matches

Uses ANTHROPIC_API_KEY / ANTHROPIC_MODEL from .env and calls Claude directly (about 30 calls,
roughly $0.30 on Sonnet). It does not touch Supabase or anyone's daily scan count.

Photos: put scripts/eval_photos/<key>.jpg next to a dish to send the photo along with the
description (the photo is what the app mostly sees, so add these over time).

REFERENCE VALUES ARE APPROXIMATE typical home-style figures, a starting point only. Before
quoting accuracy publicly, replace them with values checked against IFCT 2017 (NIN) or a
dietitian, and note the portion you weighed.
"""

import base64
import sys
import time
from pathlib import Path

import anthropic

from backend.config import get_settings
from backend.schemas import AnalyzeIn
from backend.services import ai

PHOTOS = Path(__file__).parent / "eval_photos"
TOLERANCE = 0.20  # within ±20% counts as a hit

# key, description, reference kcal (approximate; see module docstring)
DISHES = [
    ("roti-dal-sabzi", "2 roti, 1 katori toor dal, 1 katori aloo gobhi", 510),
    ("rajma-chawal", "1 plate rajma chawal", 480),
    ("poha", "ek plate poha", 270),
    ("idli-sambar", "2 idli with 1 katori sambar and coconut chutney", 330),
    ("plain-dosa", "1 plain dosa with sambar and chutney", 350),
    ("masala-dosa", "1 masala dosa, no sides", 380),
    ("aloo-paratha", "2 aloo paratha with 1 tbsp butter and a katori of dahi", 700),
    ("chicken-biryani", "1 plate chicken biryani from a restaurant", 700),
    ("chole-bhature", "chole bhature, 2 bhature", 850),
    ("samosa", "2 samosa", 520),
    ("chai", "1 cup chai with milk and sugar", 90),
    ("dal-makhani", "1 katori dal makhani, restaurant", 280),
    ("paneer-butter-masala", "1 katori paneer butter masala", 380),
    ("palak-paneer", "1 katori palak paneer, ghar ka", 250),
    ("omelette-bread", "2 egg masala omelette with 2 slices bread", 400),
    ("upma", "1 plate upma", 250),
    ("pav-bhaji", "pav bhaji, 2 pav with butter", 600),
    ("vada-pav", "1 vada pav", 300),
    ("gulab-jamun", "2 gulab jamun", 300),
    ("kadhi-chawal", "1 katori kadhi aur 1 katori chawal", 380),
    ("curd-rice", "1 katori curd rice", 220),
    ("pani-puri", "6 pani puri", 200),
    ("veg-pulao", "1 plate veg pulao", 350),
    ("khichdi", "1 katori moong dal khichdi", 200),
    ("thepla", "2 methi thepla", 240),
    ("dhokla", "4 pieces dhokla", 160),
    ("lassi", "1 glass sweet lassi", 260),
    ("chicken-curry-roti", "1 katori chicken curry, home style, with 2 roti", 450),
    ("fish-curry-rice", "Bengali fish curry (1 piece) with 1.5 katori rice", 500),
    ("maggi", "1 packet Maggi noodles", 310),
]


def request_for(key: str, description: str) -> AnalyzeIn:
    photo = PHOTOS / f"{key}.jpg"
    if photo.exists():
        data = base64.b64encode(photo.read_bytes()).decode()
        return AnalyzeIn(description=description, image_base64=data, media_type="image/jpeg")
    return AnalyzeIn(description=description)


def main(filters: list[str]) -> int:
    settings = get_settings()
    if not settings.anthropic_api_key:
        print("ANTHROPIC_API_KEY is not set (.env)")
        return 1
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=60.0, max_retries=2)
    dishes = [d for d in DISHES if not filters or any(f in d[0] for f in filters)]
    print(f"Model: {settings.anthropic_model} · {len(dishes)} dishes · hit = within ±{TOLERANCE:.0%}\n")
    print(f"{'dish':<22} {'ref':>5} {'calzy':>6} {'err':>6}  items")

    errors, hits, start = [], 0, time.time()
    for key, desc, ref in dishes:
        try:
            r = ai.analyze(request_for(key, desc), client, settings.anthropic_model)
        except Exception as e:  # keep going; one failure shouldn't stop the run
            print(f"{key:<22} {ref:>5} {'FAIL':>6}         {getattr(e, 'detail', e)}")
            continue
        err = (r.calories - ref) / ref
        errors.append(abs(err))
        hits += abs(err) <= TOLERANCE
        parts = ", ".join(f"{i.quantity:g} {i.unit} {i.name}" for i in r.items)
        flag = " " if abs(err) <= TOLERANCE else "!"
        print(f"{key:<22} {ref:>5} {r.calories:>6} {err:>+6.0%}{flag} {parts}")

    if errors:
        print(f"\nMean absolute error: {sum(errors) / len(errors):.0%} · within ±{TOLERANCE:.0%}: "
              f"{hits}/{len(errors)} · {time.time() - start:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
