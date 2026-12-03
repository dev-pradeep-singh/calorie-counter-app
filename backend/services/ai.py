"""Food analysis with Claude. The prompt is built here, never in the browser."""

import base64
import binascii
import logging
from functools import lru_cache

import anthropic
from fastapi import Depends, HTTPException, status

from backend.config import Settings, get_settings
from backend.schemas import MAX_IMAGE_B64_CHARS, AnalysisResult, AnalyzeIn

log = logging.getLogger(__name__)

SYSTEM = """\
You are the nutrition engine of Calzy, a calorie tracker built for people in India. Most meals \
you see are Indian: home-cooked (ghar ka khana), restaurant, dhaba, tiffin, street food and \
sweets, from every region (North, South, East, West, North-East), as well as everyday \
non-Indian food. Estimate calories and macronutrients (grams of protein, carbs, fat and fiber) \
as whole numbers.

Understanding the input:
- Users write in English, Hindi or Hinglish ("2 roti, aadha katori dal, thoda chawal", \
"ek plate poha", "chai kam cheeni"). Understand them; always answer in English, but keep \
familiar dish names (e.g. "Rajma chawal", not "Kidney bean curry with rice").
- Indian portions: katori (small bowl, about 150 ml cooked), roti/chapati/phulka (medium, about \
35-40 g dough), paratha, piece, plate, ladle, glass (about 250 ml), cup of chai (about 120-150 ml), \
spoon. Use these units where natural.
- If no amount is given, assume one ordinary home portion, not a restaurant portion.
- In photos, judge portions from the plate, katori, steel thali, hands or cutlery.

Accuracy:
- Account for cooking fat realistically: tadka, ghee on roti/dal, oil in sabzi, deep-fried \
items, butter or cream in restaurant gravies. Home food uses noticeably less oil than \
restaurant food; assume home-style unless the dish, wording or photo says otherwise.
- Paneer, ghee, nuts, fried snacks and mithai are calorie-dense; do not under-count them.
- Base values on Indian food composition data (IFCT/NIN) where you can.
- Packaged and branded foods (instant noodles, biscuits, namkeen, chips, chocolate, cold \
drinks, packaged dairy): use the manufacturer's nutrition label for the stated pack size, and \
add nothing extra (oil, butter, toppings) unless the user mentions it.

Output:
- Split the meal into its separate components in `items` (e.g. a thali: each roti, dal, \
sabzi, rice, raita, pickle, papad as its own item; a single dish is one item). For each item \
give a short name, a quantity (number) and unit (e.g. 2 + "roti", 1 + "katori", 150 + "g", \
1 + "glass", 1 + "plate"), and the nutrition for that whole quantity. The item name is just \
the food: never repeat the quantity or unit in it ("Poha", not "Poha plate"; "Masala omelette", \
not "Masala omelette (2 eggs)").
- `name` is a short title for the whole meal ("Dal chawal with aloo sabzi").
- Pick one fitting food emoji.
- The tip is one or two short, practical sentences that suit Indian eating (e.g. add a katori \
of dahi or salad for protein and fibre, swap one roti for extra sabzi, less ghee), never preachy.\
"""


@lru_cache
def _client(api_key: str) -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=api_key, timeout=45.0, max_retries=1)


def get_ai_client(settings: Settings = Depends(get_settings)) -> anthropic.Anthropic:
    if not settings.anthropic_api_key:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "AI analysis is not configured")
    return _client(settings.anthropic_api_key)


DIET_NOTES = {
    "veg": "The user is vegetarian (no meat, fish or egg). When a dish could be either "
    "(biryani, pulao, curry, cutlet, momos, sandwich), assume the vegetarian version unless "
    "the description or photo clearly shows meat, fish or egg.",
    "egg": "The user is eggetarian (eats eggs, no meat or fish). When a dish could be either, "
    "assume the vegetarian or egg version unless meat or fish is clearly shown or named.",
    "nonveg": "The user eats non-vegetarian food, so meat, fish and egg versions of dishes are common.",
}


def build_prompt(req: AnalyzeIn, diet: str | None = None) -> str:
    if req.description:
        prompt = f"Analyze this food: <meal>{req.description}</meal>"
        if req.image_base64:
            prompt += " A photo of it is attached."
    else:
        prompt = "Analyze the food in the attached photo."
        if req.photo_hint:
            prompt += f" The user says it is: <hint>{req.photo_hint}</hint>. Use this as a strong hint when identifying the dish."
    if diet in DIET_NOTES:
        prompt += "\n\n" + DIET_NOTES[diet]
    return prompt


def build_content(req: AnalyzeIn, diet: str | None = None) -> list[dict]:
    content: list[dict] = []
    if req.image_base64:
        if len(req.image_base64) > MAX_IMAGE_B64_CHARS:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Photo is too large")
        try:
            base64.b64decode(req.image_base64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "image_base64 is not valid base64")
        content.append(
            {"type": "image", "source": {"type": "base64", "media_type": req.media_type, "data": req.image_base64}}
        )
    content.append({"type": "text", "text": build_prompt(req, diet)})
    return content


def analyze(req: AnalyzeIn, client: anthropic.Anthropic, model: str) -> AnalysisResult:
    return analyze_content(build_content(req), client, model)


def analyze_content(content: list[dict], client: anthropic.Anthropic, model: str) -> AnalysisResult:
    try:
        response = client.messages.parse(
            model=model,
            max_tokens=4000,
            system=SYSTEM,
            output_config={"effort": "low"},
            output_format=AnalysisResult,
            messages=[{"role": "user", "content": content}],
        )
    except anthropic.BadRequestError as e:
        log.warning("Anthropic rejected request: %s", e.message)
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Could not analyze that input")
    except anthropic.RateLimitError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "AI is busy, try again shortly")
    except (anthropic.APIStatusError, anthropic.APIConnectionError) as e:
        log.error("Anthropic call failed: %r", e)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Analysis failed, try again")

    if response.stop_reason == "refusal":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Could not analyze that input")
    result = response.parsed_output
    if result is None:
        log.error("No parsed output (stop_reason=%s)", response.stop_reason)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Analysis failed, try again")
    return normalize(result)


MACROS = ("calories", "protein", "carbs", "fat", "fiber")


def normalize(result: AnalysisResult) -> AnalysisResult:
    """Clamp negatives (the schema can't express minimums for the model) and make the
    meal totals the sum of its items, so the breakdown and the total always agree."""
    items = []
    for item in result.items:
        for f in MACROS:
            setattr(item, f, max(0, getattr(item, f)))
        item.quantity = max(0.0, item.quantity)
        if item.quantity > 0:
            items.append(item)
    result.items = items
    for f in MACROS:
        total = sum(getattr(i, f) for i in items) if items else getattr(result, f)
        setattr(result, f, max(0, total))
    return result
