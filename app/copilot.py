"""LLM layer for the retention copilot: a PM-facing explanation, an offer rationale and a customer message.

Gemini is used when GEMINI_API_KEY is set in .env (scripts/llm.py). Every answer is cached in
outputs/llm_cache/copilot.jsonl, keyed by user and language. With no key, or if the call fails,
deterministic templates built from the same facts are returned, so the app always works.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
CACHE = ROOT / "outputs" / "llm_cache" / "copilot.jsonl"

SYSTEM = (
    "You are a retention analyst at Tarang Music, an Indian music-streaming subscription app. "
    "You get facts about ONE subscriber whose plan is about to expire: churn probability, risk persona, "
    "the model's top reasons (from SHAP), and the offer chosen by the retention playbook. "
    "Write for a product manager: plain English, no jargon, no made-up facts, and never claim to know "
    "the person's motives; say what the data suggests. Then draft ONE short push/email message to the "
    "subscriber (max 45 words, warm, no pressure, no fake urgency, mention the offer concretely, "
    "no personal data). Return JSON with keys: pm_summary (2-3 sentences), why_offer (1-2 sentences), "
    "message_subject (max 8 words), message_body."
)
LANG_NOTE = {"English": "Write the subscriber message in simple English.",
             "Hinglish": "Write the subscriber message in natural Hinglish (Hindi words in Latin script mixed "
                         "with English, as Indian apps write push notifications). PM text stays in English."}

OFFER_COPY = {
    "A": {"English": ("30% off your next month", "Switch on auto-renew today and your next month is 30% off. Your playlists stay exactly where you left them."),
          "Hinglish": ("Agle mahine 30% off", "Aaj auto-renew on karo aur agla mahina 30% off. Aapki playlists bilkul waise hi rahengi.")},
    "B": {"English": ("Your next month is on us", "We'd love you to stay. Your next month of Tarang Premium is free, no catch. Tell us what we can do better."),
          "Hinglish": ("Agla mahina free!", "Hum chahte hain aap rukein. Tarang Premium ka agla mahina bilkul free. Batayein hum kya behtar kar sakte hain.")},
    "C": {"English": ("A playlist made for you", "We picked songs you'll love based on what you play most. Take a listen, and check your payment details so your music never stops."),
          "Hinglish": ("Aapke liye nayi playlist", "Aapki favourite songs se ek nayi playlist banayi hai. Suniye, aur payment details check kar lijiye taaki music na ruke.")},
}


def _key(user: dict, lang: str) -> str:
    return hashlib.sha1(f"{user['msno']}|{lang}|{user['offer']}|v1".encode()).hexdigest()[:20]


def _load_cache() -> dict:
    if not CACHE.exists():
        return {}
    out = {}
    for line in CACHE.read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            out[r["key"]] = r["answer"]
    return out


def pct(p: float) -> str:
    return "over 99%" if p > 0.99 else f"{p:.0%}"


def template(user: dict, lang: str) -> dict:
    reasons = [r for r in (user.get("reason1"), user.get("reason2"), user.get("reason3")) if r]
    subj, body = OFFER_COPY[user["offer"]][lang]
    return {
        "pm_summary": (f"This subscriber has a {pct(user['prob'])} chance of not renewing (risk decile {user['risk_decile']}) "
                       f"and belongs to the '{user['persona']}' group. The model's main reasons: "
                       + "; ".join(r[0].lower() + r[1:] for r in reasons) + "."),
        "why_offer": f"Playbook offer: {user['offer_name']}. {user.get('persona_angle', '')}",
        "message_subject": subj, "message_body": body, "source": "template",
    }


def explain(user: dict, lang: str = "English", use_llm: bool = True) -> dict:
    cache = _load_cache()
    k = _key(user, lang)
    if k in cache:
        return {**cache[k], "source": cache[k].get("source", "gemini") + " (cached)"}
    if not use_llm:
        return template(user, lang)
    try:
        from llm import get_llm
        llm = get_llm(min_interval_s=1.0, temperature=0.4)
        facts = {k_: user.get(k_) for k_ in ["prob", "risk_decile", "persona", "persona_angle", "reason1", "reason2", "reason3",
                                              "offer", "offer_name", "price_inr_month", "ev_inr"]}
        facts["prob"] = pct(user["prob"])
        ans = llm.generate_json(SYSTEM + " " + LANG_NOTE[lang], json.dumps(facts, default=str), retries=5)
        need = {"pm_summary", "why_offer", "message_subject", "message_body"}
        if not need <= set(ans):
            raise ValueError("missing keys")
        ans = {k_: str(ans[k_]) for k_ in need}
        ans["source"] = f"gemini ({llm.model})"
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        with CACHE.open("a") as fh:
            fh.write(json.dumps({"key": k, "answer": ans}) + "\n")
        return ans
    except Exception as e:                      # no key, quota, network: fall back
        out = template(user, lang)
        out["source"] = f"template (LLM unavailable: {type(e).__name__})"
        return out
