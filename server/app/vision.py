"""Reads photos with Claude. Returns findings only: treatments and doses come from agronomy.py."""
import base64
import json
import os

import anthropic

from .agronomy import ISSUES, SEVERITIES

MODEL = os.environ.get("VISION_MODEL", "claude-opus-5-6")
LANGUAGES = {"en": "English", "hi": "Hindi", "te": "Telugu", "ta": "Tamil"}


class NotConfigured(Exception):
    """No working AI credentials or no credit; keep the photo queued."""


class Retry(Exception):
    """Temporary problem; try again later."""


class Rejected(Exception):
    """This photo cannot be analysed."""


def _obj(props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def _enum(*v):
    return {"type": "string", "enum": list(v)}


_READING = {"anyOf": [{"type": "null"}, _obj({
    "value": {"type": "number"},
    "unit": _enum("kg_per_ha", "mg_per_kg", "percent", "ds_per_m", "ph", "other")})]}
CARD_KEYS = ("ph", "n", "p", "k", "oc", "ec", "zn", "fe", "s", "b")
CARD_SCHEMA = _obj({"is_soil_report": {"type": "boolean"}, "readable": {"type": "boolean"},
                    **{k: _READING for k in CARD_KEYS}})
SOIL_SCHEMA = _obj({
    "is_soil": {"type": "boolean"},
    "texture": _enum("sandy", "loamy", "clay", "black", "red", "unknown"),
    "moisture": _enum("dry", "moist", "wet", "unknown"),
    "condition": _enum("good", "cracked", "crusted", "salty", "eroded", "unknown"),
    "confidence": {"type": "integer"}})
SCAN_SCHEMA = _obj({
    "photo_usable": {"type": "boolean"},
    "issue": _enum(*ISSUES), "severity": _enum(*SEVERITIES), "confidence": {"type": "integer"},
    "trend": _enum("first", "improving", "stable", "worsening", "cannot_compare"),
    "symptoms": {"type": "string"}})

CARD_PROMPT = """This photo should show an Indian Soil Health Card or a soil laboratory report. Copy the printed test values.
Use null for anything missing, unreadable or ambiguous; a wrong number leads to wrong fertiliser, so never guess or fill in typical values.
Give each value with its printed unit. n, p and k are available nitrogen, phosphorus and potassium test results, not recommended doses. oc is organic carbon in percent; ec is electrical conductivity in dS/m; zn, fe, s and b are in mg/kg (ppm)."""
SOIL_PROMPT = """This photo should show field soil. Describe only what is visible: texture class, surface moisture and condition.
Nutrients and pH cannot be seen in a photo. Use "unknown" when unsure. confidence is 0-100."""
SCAN_PROMPT = """You are checking a farmer's {crop} crop, {age} days after sowing. The LAST photo is the new one. {history}
Decide the single most important problem visible in the new photo.
- photo_usable is false when the photo is blurred, too dark, or does not show a crop plant; then use issue "unclear".
- Use "unclear" when the signs do not let you choose, and "other" for a clear problem not in the list.
- confidence is 0-100 and should be honest: many leaf problems look alike.
- severity: mild = a few spots, moderate = spreading, critical = the crop may be lost without quick action.
- trend compares the new photo with the earlier ones: {trend_rule}
- symptoms: one or two short sentences in simple {language}, saying what is seen on the plant. Do not name any medicine, product or dose."""


def _image(jpeg):
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                        "data": base64.standard_b64encode(jpeg).decode()}}


def _ask(content, schema):
    try:
        reply = anthropic.Anthropic(timeout=120).beta.messages.create(
            model=MODEL, max_tokens=16000, betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema}},
            messages=[{"role": "user", "content": content}])
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
        raise NotConfigured from e
    except (anthropic.RateLimitError, anthropic.APIConnectionError) as e:
        raise Retry(type(e).__name__) from e
    except anthropic.APIStatusError as e:
        if "credit balance" in str(e.message):  # an account problem, not a problem with the photo
            raise NotConfigured from e
        if e.status_code >= 500:
            raise Retry(type(e).__name__) from e
        raise Rejected("ai_rejected") from e
    except (anthropic.AnthropicError, TypeError) as e:  # the SDK found no credentials at all
        raise NotConfigured from e
    if reply.stop_reason == "refusal":
        raise Rejected("ai_declined")
    if reply.stop_reason != "end_turn":
        raise Retry(str(reply.stop_reason))
    texts = [b.text for b in reply.content if b.type == "text"]
    try:
        return json.loads(texts[-1])
    except (IndexError, ValueError) as e:
        raise Retry("bad_json") from e


def _clamp(v):
    return max(0, min(100, int(v)))


def read_soil_card(jpeg):
    raw = _ask([_image(jpeg), {"type": "text", "text": CARD_PROMPT}], CARD_SCHEMA)
    if not raw["is_soil_report"]:
        raise Rejected("not_soil_card")
    return clean_card(raw)


def clean_card(raw):
    """Convert to the units the app uses; drop values that make no sense."""
    limits = {"ph": (3, 11), "n": (1, 1500), "p": (0.1, 300), "k": (1, 2000), "oc": (0.01, 10),
              "ec": (0.01, 20), "zn": (0.01, 50), "fe": (0.01, 500), "s": (0.1, 500), "b": (0.01, 20)}
    allowed = {"ph": ("ph", "other"), "oc": ("percent",), "ec": ("ds_per_m",), "n": ("kg_per_ha", "mg_per_kg"),
               "p": ("kg_per_ha", "mg_per_kg"), "k": ("kg_per_ha", "mg_per_kg")}
    out = {}
    for key in CARD_KEYS:
        r = raw.get(key)
        if not r or r["unit"] not in allowed.get(key, ("mg_per_kg",)):
            continue
        v = r["value"] * 2.24 if key in ("n", "p", "k") and r["unit"] == "mg_per_kg" else r["value"]
        if limits[key][0] <= v <= limits[key][1]:
            out[key] = round(v, 2)
    if not out:
        raise Rejected("card_unreadable")
    return out


def assess_soil_photo(jpeg):
    raw = _ask([_image(jpeg), {"type": "text", "text": SOIL_PROMPT}], SOIL_SCHEMA)
    if not raw["is_soil"]:
        raise Rejected("not_soil")
    raw["confidence"] = _clamp(raw["confidence"])
    return raw


def analyse_scan(jpeg, crop, age_days, previous, language):
    """previous: oldest first, [{"jpeg", "days_ago", "issue", "severity"}]."""
    content = []
    for p in previous:
        content += [{"type": "text", "text": f"Earlier photo, {p['days_ago']} days before the new one. Finding then: {p['issue']}, {p['severity']}."},
                    _image(p["jpeg"])]
    content += [{"type": "text", "text": "New photo:"}, _image(jpeg)]
    prompt = SCAN_PROMPT.format(
        crop=crop.replace("_", " "), age=age_days, language=LANGUAGES.get(language, "English"),
        history="Earlier photos of the same field come first." if previous else "There are no earlier photos.",
        trend_rule='"improving", "stable" or "worsening", or "cannot_compare" if they show different things.' if previous
        else 'use "first".')
    return clean_scan(_ask(content + [{"type": "text", "text": prompt}], SCAN_SCHEMA), bool(previous))


def clean_scan(raw, has_previous):
    """Make the parts of the answer agree with each other."""
    r = {k: raw[k] for k in ("issue", "severity", "trend", "symptoms")}
    r["confidence"] = _clamp(raw["confidence"])
    if not raw["photo_usable"]:
        r["issue"] = "unclear"
    if r["issue"] == "unclear":
        r.update(severity=None, trend="cannot_compare" if has_previous else "first")
    elif r["issue"] == "healthy":
        r["severity"] = "healthy"
    elif r["severity"] == "healthy":
        r["severity"] = "mild"
    if not has_previous:
        r["trend"] = "first"
    elif r["trend"] == "first":
        r["trend"] = "cannot_compare"
    return r
