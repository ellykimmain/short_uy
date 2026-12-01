import re


def score_brief(brief: dict, duration: int) -> dict:
    hook = str(brief.get("hook", ""))
    narration = str(brief.get("narration", ""))
    title = str(brief.get("title", ""))
    visual = str(brief.get("visual_prompt", ""))

    hook_score = 100
    if len(hook) < 18:
        hook_score -= 15
    if len(hook) > 110:
        hook_score -= 10
    if not re.search(r"\?|\bwhy\b|\bwhat\b|\bif\b|\bdon't\b|\bnever\b", hook, re.I):
        hook_score -= 10

    target_words = max(25, int(duration * 2.2))
    word_count = len(narration.split())
    pacing_score = max(45, 100 - abs(word_count - target_words) * 2)
    visual_score = 100 if len(visual) >= 80 else 75 if len(visual) >= 35 else 55
    title_score = 100 if 20 <= len(title) <= 90 else 80
    loop_score = 100 if re.search(r"\b(reset|again|return|notice|listen|breathe|repeat)\b", narration, re.I) else 75

    overall = round(hook_score * 0.30 + pacing_score * 0.20 + visual_score * 0.20 + title_score * 0.10 + loop_score * 0.20)
    return {
        "hook": max(0, hook_score),
        "pacing": max(0, min(100, pacing_score)),
        "visual": visual_score,
        "title": title_score,
        "loop": loop_score,
        "overall": overall,
        "pass": overall >= 78,
    }


def score_longform(brief: dict, duration: int, phases: list, description: str) -> dict:
    """Score a long-form package (title, scripts, description, visual, series place)."""
    import re

    title = str(brief.get("title", ""))
    reset = str(brief.get("reset_script", ""))
    encode = str(brief.get("encode_script", ""))
    visual = str(brief.get("visual_prompt", ""))
    desc = description or ""

    title_score = 100 if 24 <= len(title) <= 105 else 80
    reset_words = len(reset.split())
    encode_words = len(encode.split())
    pacing = 100
    if not 90 <= reset_words <= 230:
        pacing -= 18
    if not 35 <= encode_words <= 130:
        pacing -= 18
    if not reset or not encode:
        pacing -= 30
    visual_score = 100 if len(visual) >= 80 else 80 if len(visual) >= 45 else 55

    structure = 100
    if not phases or len(phases) < 2:
        structure -= 40
    stamps = re.findall(r"\d{1,2}:\d{2}", desc)
    if len(stamps) < max(4, len(phases or [])):
        structure -= 20
    for phase in phases or []:
        if phase.title not in desc:
            structure -= 20
    # the film has to say which episode of the eight it is, or the series is invisible
    if not re.search(r"(of|/)\s*8\b", desc, re.I):
        structure -= 15
    if "HOW TO LISTEN" not in desc.upper() and "듣는 방법" not in desc:
        structure -= 15

    # the disclaimer legitimately mentions "not medical treatment": strip those lines
    claim_text = " ".join(
        line for line in f"{title}\n{desc}".splitlines()
        if "not medical treatment" not in line.lower() and "의학적 치료" not in line
    )
    claims = re.search(
        r"\b(cures?|treats?|treatment|heals?|guarantee[sd]?|guarantees?)\b",
        claim_text, re.I,
    )
    safety = 100 if not claims else 55

    overall = round(title_score * 0.15 + pacing * 0.3 + visual_score * 0.15 + structure * 0.25 + safety * 0.15)
    return {
        "title": title_score,
        "pacing": max(0, pacing),
        "visual": visual_score,
        "structure": max(0, structure),
        "safety": safety,
        "overall": max(0, overall),
        "pass": overall >= 78 and structure >= 70 and safety >= 80,
    }
