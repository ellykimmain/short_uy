"""The long-form blueprint: an eight-stage session, a timestamped description, guide scripts.

Reference channels in this niche (@브레인소다 and similar) do not publish an hour of
undifferentiated tone. They publish a *session* that moves, and the movement is
the product: the viewer should feel handled by someone who knows the order in
which a body lets go. Ours runs as one protocol, eight stages:

    awareness -> release -> reset -> clearing -> resonance -> receptivity
    -> encoding -> integration

1. **Somatic Awareness** - notice what the body is holding before changing it.
2. **Tension & Stress Release** - long exhales carry the old grip out.
3. **Nervous System Reset** - sympathetic overdrive off, parasympathetic on.
4. **Deep Clearing & Purification** - rinse the mental static until the space is clean.
5. **Frequency Alignment** - the carrier and a slow theta rhythm settle into that space.
6. **Open Receptivity** - doubt and urgency set down; open without reaching.
7. **Abundance & Luck Encoding** - what is wanted is imprinted as already natural.
8. **Deep Integration & Sleep** - the imprint settles while the body sleeps.

Each stage carries its own title, intent, one-line card subtitle and guide hint,
so the description, the burned-in chapter cards and the narration cannot drift
apart: they are all rendered from this list.
"""

from __future__ import annotations

from dataclasses import dataclass

# Stage keys (stable: metadata, timeline roles and caption files use them) -----
SOMATIC = "somatic"
RELEASE = "release"
RESET = "reset"
CLEARING = "clearing"
ALIGNMENT = "alignment"
RECEPTIVE = "receptive"
ENCODE = "encode"
INTEGRATE = "integrate"

STAGE_ORDER = (SOMATIC, RELEASE, RESET, CLEARING, ALIGNMENT, RECEPTIVE, ENCODE, INTEGRATE)
STAGE_COUNT = len(STAGE_ORDER)

# The one-line arc printed at the top of the description.
ARC_EN = "awareness → release → reset → clearing → resonance → receptivity → encoding → integration"
ARC_KO = "인식 → 배출 → 리셋 → 정화 → 공명 → 수용 → 각인 → 통합"


@dataclass(frozen=True)
class StageSpec:
    key: str
    en_title: str
    ko_title: str
    en_intent: str
    ko_intent: str
    en_short: str
    ko_short: str
    en_guide: str
    ko_guide: str
    weight: int


STAGES: tuple[StageSpec, ...] = (
    StageSpec(
        SOMATIC,
        "Somatic Awareness",
        "몸의 긴장 인식",
        "Notice what the body is holding - the tight jaw, the braced shoulders, the fatigue "
        "that has not been named yet. Nothing is fixed here; it is only felt.",
        "몸이 어디를 붙들고 있는지 먼저 알아차립니다. 굳은 턱, 올라간 어깨, 아직 이름 붙지 않은 피로까지. "
        "여기서는 고치지 않고, 그저 느끼기만 합니다.",
        "notice · name · allow",
        "알아차리기",
        "Guide awareness only: name what the body holds, no fixing, no diagnosis. "
        "Ask nothing of the listener but noticing.",
        "알아차리기만 안내: 몸이 붙들고 있는 것을 말해 주고, 고치거나 진단하지 말 것.",
        2,
    ),
    StageSpec(
        RELEASE,
        "Tension & Stress Release",
        "묵은 긴장 배출",
        "What was noticed leaves on the out-breath: long exhales that loosen the grip "
        "layer by layer, until the weight is a little further away.",
        "알아차린 것을 긴 날숨에 실어 밖으로 내보냅니다. 오래된 긴장이 한 겹씩 풀리고, "
        "무게가 조금씩 멀어집니다.",
        "long exhale · let go",
        "내보내기",
        "Guide release: exhale longer than inhale, a soft sound on the out-breath, "
        "the grip loosening on its own. No forcing, no medical claims.",
        "배출 안내: 날숨을 들숨보다 길게, 내쉬며 긴장이 스스로 풀리게. 억지로 하지 말 것.",
        3,
    ),
    StageSpec(
        RESET,
        "Nervous System Reset",
        "자율신경 리셋",
        "The alarm switches off: sympathetic overdrive comes down and the parasympathetic "
        "mode takes over, so the body stops bracing for something that is not coming.",
        "경계 모드가 꺼집니다. 교감신경의 과각성이 내려가고 부교감신경의 안정 모드로 넘어갑니다. "
        "몸이 더 이상 무언가를 대비하지 않습니다.",
        "parasympathetic calm",
        "자율신경 안정",
        "Guide the switch: slower breathing, heaviness, warmth, safety. Describe the "
        "felt sense only - never claim to treat or cure anything.",
        "전환 안내: 느린 호흡, 무거움, 온기, 안전감. 느낌만 말하고 치료·효능은 주장하지 말 것.",
        3,
    ),
    StageSpec(
        CLEARING,
        "Deep Clearing & Purification",
        "내면 정화",
        "Rinse the mental static away - the leftover sentences, the afterimages of the day - "
        "until the inner space is clean, quiet and unclaimed.",
        "생각의 잔음과 하루의 잔상을 씻어냅니다. 안쪽 공간이 깨끗하고 조용해지고, "
        "아무것도 붙잡지 않은 상태가 됩니다.",
        "clean · quiet · empty",
        "비우고 씻기",
        "Guide clearing: empty the mental noise, picture clear water or a clean sky, "
        "nothing to solve. Keep it gentle and unhurried.",
        "정화 안내: 잡념을 비우고 맑은 물이나 빈 하늘을 그리게. 풀어야 할 문제는 없다고 말할 것.",
        3,
    ),
    StageSpec(
        ALIGNMENT,
        "Frequency Alignment",
        "주파수 공명",
        "Into that clean space the carrier and a slow theta rhythm settle: the sound becomes "
        "the reference the body slows down to.",
        "깨끗해진 공간에 주파수와 느린 세타 리듬이 자리 잡습니다. 소리가 몸이 따라가는 기준이 됩니다.",
        "tone · slow theta",
        "공명 맞추기",
        "Guide alignment: rest attention on the tone and the slow rhythm underneath. "
        "Describe it as a gentle rhythm; make no brainwave or medical claim.",
        "공명 안내: 소리와 그 아래 느린 리듬에 주의를 두게. 뇌파·의학적 효능은 주장하지 말 것.",
        3,
    ),
    StageSpec(
        RECEPTIVE,
        "Open Receptivity",
        "수용 상태 열기",
        "Doubt, urgency and the need to check are set down. The mind opens without reaching "
        "for anything, which is the only state in which something new can land.",
        "의심과 조급함, 확인하려는 마음을 내려놓습니다. 붙잡지 않아도 열려 있는 상태, "
        "새로운 것이 들어올 수 있는 유일한 자리입니다.",
        "resistance down · open",
        "열린 수용",
        "Guide openness: put down doubt and urgency, no needing, no bargaining. "
        "Openness is described as a feeling, never as a transaction.",
        "수용 안내: 의심·조급함·거래하는 마음을 내려놓게. 열림은 느낌으로만 말할 것.",
        2,
    ),
    StageSpec(
        ENCODE,
        "Abundance & Luck Encoding",
        "행운·풍요 각인",
        "What you want is imprinted as already natural - opportunity, ease and abundance "
        "arriving without strain, received rather than chased.",
        "원하는 것을 이미 자연스러운 현실처럼 각인합니다. 기회와 풍요, 힘들이지 않는 흐름을 "
        "쫓지 않고 받아들이는 상태로 새깁니다.",
        "imprint · abundance",
        "각인",
        "Guide encoding: imagine receiving what is wanted as already possible, with "
        "gratitude and no urgency. Never guarantee luck, money, health or an outcome.",
        "각인 안내: 원하는 것이 이미 가능한 것처럼, 감사와 함께 조급함 없이. 행운·돈·건강을 보장하지 말 것.",
        3,
    ),
    StageSpec(
        INTEGRATE,
        "Deep Integration & Sleep",
        "통합과 깊은 휴식",
        "The imprinted state is left to settle into the body, and the session hands over "
        "to complete rest and deep sleep.",
        "각인된 상태가 몸에 안착하도록 그대로 둡니다. 이제 온전한 휴식과 깊은 잠으로 넘깁니다.",
        "settle · deep sleep",
        "통합과 수면",
        "Guide integration: let it settle, encourage sleep, nothing more to do. "
        "No promises about what will happen tomorrow.",
        "통합 안내: 그대로 두고 잠으로 이어지게. 내일의 결과를 약속하지 말 것.",
        3,
    ),
)

_BY_KEY = {stage.key: stage for stage in STAGES}

# Compatibility views (older callers/scripts imported these dictionaries).
PHASE_TITLES = {stage.key: (stage.en_title, stage.ko_title) for stage in STAGES}
PHASE_INTENT = {stage.key: (stage.en_intent, stage.ko_intent) for stage in STAGES}
PHASE_GUIDE_HINT = {stage.key: (stage.en_guide, stage.ko_guide) for stage in STAGES}
STAGE_WEIGHTS = {stage.key: stage.weight for stage in STAGES}


@dataclass(frozen=True)
class Phase:
    key: str
    title: str
    start: int
    end: int
    intent: str
    number: int = 0
    short: str = ""

    @property
    def length(self) -> int:
        return max(0, self.end - self.start)


def timestamp(seconds: float) -> str:
    seconds = int(max(0, round(seconds)))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def _split_bounds(duration: int, weights: list[int], snap: int) -> list[int]:
    """Split ``duration`` into integers proportional to ``weights``, snapped to ``snap``.

    Every stage keeps at least one snap unit, and the last stage always ends on
    ``duration`` so the chapters tile the film exactly.
    """
    count = len(weights)
    total = float(sum(weights)) or 1.0
    edges: list[float] = []
    acc = 0.0
    for weight in weights[:-1]:
        acc += duration * weight / total
        edges.append(acc)

    bounds = [0]
    for index, edge in enumerate(edges):
        snapped = int(round(edge / snap)) * snap
        low = bounds[-1] + snap
        high = duration - snap * (count - 1 - index)
        if high < low:
            high = low
        bounds.append(max(low, min(int(snapped), high)))
    bounds.append(duration)
    for i in range(1, len(bounds)):
        bounds[i] = max(bounds[i], bounds[i - 1])
    return bounds


def _snap_for(duration: int) -> int:
    """Rounding unit for the stage boundaries: seconds, 5 s, 30 s or a minute."""
    if duration >= 1800:
        return 60
    if duration >= 900:
        return 30
    if duration >= 300:
        return 10
    if duration >= 120:
        return 5
    return 1


def build_phases(duration: int, language: str = "English") -> list[Phase]:
    """The eight stages laid across ``duration`` seconds, in order, without gaps.

    Long sessions round to clean boundaries (a minute from 30 min up, 30 s from
    15 min, 10 s from 5 min) so the chapters read like a produced session; a
    short preview is split into whole seconds, and anything under eight seconds
    is degenerate but still returns eight ordered phases for previews/tests.
    """
    duration = int(round(float(duration)))
    if duration <= 0:
        raise ValueError("duration must be positive")
    ko = str(language).lower().startswith("ko")
    weights = [stage.weight for stage in STAGES]

    if duration < len(STAGES):
        bounds = [0] + [min(i + 1, duration) for i in range(len(STAGES))]
    else:
        snap = max(1, min(_snap_for(duration), duration // len(STAGES)))
        bounds = _split_bounds(duration, weights, snap)

    phases: list[Phase] = []
    for index, stage in enumerate(STAGES, start=1):
        title = (f"{index}단계 · {stage.ko_title}" if ko
                 else f"Stage {index} · {stage.en_title}")
        phases.append(Phase(
            key=stage.key,
            title=title,
            start=bounds[index - 1],
            end=bounds[index],
            intent=stage.ko_intent if ko else stage.en_intent,
            number=index,
            short=stage.ko_short if ko else stage.en_short,
        ))
    return phases


def phase_by_key(phases: list[Phase], key: str) -> Phase | None:
    """The phase carrying ``key`` (``None`` when the list is empty)."""
    for phase in phases:
        if phase.key == key:
            return phase
    return None


def phase_boundary(duration: int) -> int:
    """Where the encoding stage (stage 7) begins - what used to be "phase two"."""
    encode = phase_by_key(build_phases(duration), ENCODE)
    return encode.start if encode else int(duration)


def default_reset_script(frequency: float, theme: str = "Sleep") -> str:
    """~165 words: about 110 seconds at the slow pace the TTS voice uses.

    Covers stages 1-3 (awareness, release, reset) so the guided opening walks the
    listener through the first half of the arc instead of skipping to calm.
    """
    return (
        "Welcome. Let your body find a comfortable place to rest. "
        "There is nothing to do for a while, and nothing to get right. "
        "Before anything changes, just notice what you are carrying. "
        "The jaw. The shoulders. The place behind your eyes. "
        "Notice where your body is holding on, and how long it has been holding. "
        "Now let the out-breath be longer than the in-breath, and let that grip start to open. "
        "Breathe in through your nose. And a long, easy out, as if you were setting something down. "
        "Again. In. And out. Each exhale takes a little of the weight with it. "
        "Feel the bed, the chair or the floor holding you up, and let it do the work. "
        "The sound underneath is a quiet tone with a soft binaural layer, and a rhythm that slows as you do. "
        "You do not have to follow it. "
        "If your mind wanders, that is fine. Come back to the sound, and to the next slow breath. "
        "The shoulders soften once more. The breath slows on its own. "
        "From here the session moves through eight gentle stages, and you can sleep through any of them."
    )


def default_encode_script(frequency: float, theme: str = "Abundance") -> str:
    """~90 words: about 55-70 seconds."""
    return (
        "Now that the space is clear, stay with this open feeling. "
        "Nothing needs to be forced, and nothing needs to be checked. "
        "Picture, very simply, the thing you would like to receive - "
        "a day that goes easily, an opportunity that finds you, a life that feels lighter. "
        "Imagine it as already natural, as if it had quietly been on its way. "
        "Let your body respond as if it were true: the chest, the hands, the breath. "
        "Then let the picture go and let it settle into you. "
        "The tone will keep going. You can stop listening, and simply sleep."
    )


def build_description(
    title: str,
    phases: list[Phase],
    frequency: float,
    theme: str,
    hashtags: list[str] | None = None,
    language: str = "English",
    duration: int | None = None,
    binaural_hz: float = 6.0,
    ambience: str = "rain and water",
    headphones: bool = True,
    disclaimer: bool = True,
) -> str:
    """Compose a YouTube description: the eight stages as real timestamped chapters."""
    ko = str(language).lower().startswith("ko")
    total = duration or (phases[-1].end if phases else 0)
    tags = hashtags or []
    encode = phase_by_key(phases, ENCODE)
    lines: list[str] = [title.strip(), ""]

    if ko:
        lines.append("여덟 단계로 이어지는 세션입니다. 앞 단계에서 비운 자리에 다음 단계가 쌓입니다.")
        lines.append(ARC_KO)
        lines.append("안내 음성은 앞부분에만 있고, 이후에는 소리만 흐릅니다.")
        lines.append("")
        for phase in phases:
            lines.append(f"{timestamp(phase.start)}  {phase.title}")
            lines.append(f"    {phase.intent}")
            lines.append("")
        lines.append("듣는 방법")
        if headphones:
            lines.append("• 이어폰이나 헤드폰을 권합니다. 좌우 귀에 아주 조금 다른 주파수가 들어가는 바이노럴 비트가 들어 있습니다.")
        lines.append("• 볼륨은 '겨우 들리는 정도'로 낮게 두세요. 크게 들을수록 편안하지 않습니다.")
        lines.append("• 누워서, 조명을 낮추고 들으세요. 안내가 끝난 뒤에는 아무것도 따라 하지 않아도 됩니다.")
        if encode:
            lines.append(f"• 각인 구간만 듣고 싶다면 {timestamp(encode.start)}로 이동하세요.")
        lines.append("• 잠이 들면 그대로 두세요. 영상은 자동으로 이어집니다.")
        lines.append("")
        if disclaimer:
            lines.append("이 영상은 휴식과 수면을 돕기 위한 사운드입니다. 의학적 치료나 효능을 보장하지 않으며, "
                         "몸이 불편하면 듣기를 멈추고 쉬세요.")
            lines.append("")
        length_text = f"{total}초" if total < 60 else timestamp(total)
        intro = (f"{int(round(frequency))} Hz와 바이노럴 {binaural_hz:g} Hz, "
                 f"{ambience} 앰비언스를 {length_text} 동안 이어 붙인 세션입니다.")
    else:
        lines.append("An eight-stage session. Each stage clears the ground for the next one.")
        lines.append(ARC_EN)
        lines.append("The opening minutes are guided; after that the sound is left open.")
        lines.append("")
        for phase in phases:
            lines.append(f"{timestamp(phase.start)}  {phase.title}")
            lines.append(f"    {phase.intent}")
            lines.append("")
        lines.append("HOW TO LISTEN")
        if headphones:
            lines.append("• Headphones recommended - the binaural layer gives each ear a slightly different frequency.")
        lines.append("• Keep the volume low, just audible. Louder is not more effective.")
        lines.append("• Lie down, lights low. After the intro there is nothing to follow; let it play.")
        if encode:
            lines.append(f"• Want only the encoding stage? Skip to {timestamp(encode.start)}.")
        lines.append("• If you fall asleep, leave it running. The session continues on its own.")
        lines.append("")
        if disclaimer:
            lines.append("This is a rest and sleep soundscape, not medical treatment. "
                         "It makes no health or financial promises. If you feel uncomfortable, stop and rest.")
            lines.append("")
        length_text = f"{total}-second" if total < 60 else timestamp(total)
        intro = (f"A {length_text} session of {int(round(frequency))} Hz with a soft "
                 f"{binaural_hz:g} Hz binaural layer under {ambience} ambience.")

    lines.append(intro)
    if tags:
        lines.append("")
        lines.append(" ".join(tag if str(tag).startswith("#") else f"#{tag}" for tag in tags))
    return "\n".join(lines).strip() + "\n"


def cue_windows(
    duration: int,
    phases: list[Phase],
    reset_seconds: float = 105.0,
    encode_seconds: float = 55.0,
    include_encode_cue: bool = True,
) -> list[tuple[float, float, str]]:
    """Narration windows: the guided opening and the optional encoding cue."""
    cues: list[tuple[float, float, str]] = []
    reset_len = min(float(reset_seconds), max(20.0, duration * 0.25))
    cues.append((0.0, reset_len, RESET))
    encode = phase_by_key(phases, ENCODE)
    if include_encode_cue and encode is not None:
        start = float(encode.start) + 4.0
        if start + 5.0 < duration:
            cues.append((start, min(float(encode_seconds), duration - start - 2.0), ENCODE))
    return cues
