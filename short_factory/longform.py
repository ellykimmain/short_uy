"""The long-form blueprint: three phases inside every film, eight films in the series.

Reference channels in this niche (@브레인소다 and similar) do not publish an hour of
undifferentiated tone, and they do not pack a whole curriculum into one film either.
They publish a *session* that moves, and they publish it as a numbered series so the
same viewer comes back for the next step.

Our structure therefore has two axes:

**Inside one film: three phases.**

1. **Opening & Grounding** - settle the room and the breath, give the body its weight
   back. Nothing is asked of the listener yet.
2. **Deep Immersion** - the long middle. The carrier and the slow rhythm do the work
   while the guide steps back; there is nothing to follow but the sound.
3. **Integration & Rest** - land it: keep the body heavy and warm, leave the sound open,
   let sleep arrive on its own.

Three chapters, not eight: a viewer can hold three timestamps in their head, and the
film does not read as a checklist.

**Across the channel: eight episodes.** Each film is one step of the protocol
(``Stage 1/8`` .. ``Stage 8/8``). The description says which step this is and which
one comes next, so the series pulls the viewer forward:

    awareness -> release -> reset -> clearing -> resonance -> receptivity
    -> encoding -> integration

Both axes are declared here, and everything else is rendered from them: the burned-in
cards, the narration windows, the YouTube description and the metadata cannot drift
apart, because they are all read off these two lists.
"""

from __future__ import annotations

from dataclasses import dataclass

# Series stage keys (stable: metadata, timeline roles and caption files use them) --
SOMATIC = "somatic"
RELEASE = "release"
RESET = "reset"
CLEARING = "clearing"
ALIGNMENT = "alignment"
RECEPTIVE = "receptive"
ENCODE = "encode"
INTEGRATE = "integrate"

# The one-line arc printed at the top of the description.
ARC_EN = "awareness → release → reset → clearing → resonance → receptivity → encoding → integration"
ARC_KO = "인식 → 배출 → 리셋 → 정화 → 공명 → 수용 → 각인 → 통합"

# Phase keys (the three chapters inside one film) ---------------------------------
GROUNDING = "grounding"
IMMERSION = "immersion"
REST = "rest"

PHASE_ORDER = (GROUNDING, IMMERSION, REST)


@dataclass(frozen=True)
class PhaseSpec:
    """One chapter inside a single film."""

    key: str
    en_title: str
    ko_title: str
    en_intent: str
    ko_intent: str
    en_short: str
    ko_short: str
    weight: int
    palette: tuple[tuple[int, int, int], ...]


# Weights are the 5 / 17 / 8 split of a 30 minute film: 05:00 and 22:00.
# Each phase also carries its own night palette - midnight blue, warm amber, deep
# indigo - so the colour of the picture changes with the phase instead of running
# the same blue for half an hour.
PHASES: tuple[PhaseSpec, ...] = (
    PhaseSpec(
        GROUNDING,
        "Opening & Grounding",
        "도입과 안착",
        "Settle the room and the breath: lights low, the body's weight given back to the bed, "
        "the jaw and shoulders allowed to drop. Nothing is asked of you yet.",
        "방과 호흡을 먼저 가라앉힙니다. 조명을 낮추고, 몸의 무게를 침대에 맡기고, 턱과 어깨를 내려놓습니다. "
        "아직 아무것도 하지 않아도 됩니다.",
        "settle · breathe · let go",
        "가라앉히기",
        5,
        # midnight blue with moonlight silver
        ((4, 10, 28), (14, 38, 72), (86, 126, 172), (224, 236, 248)),
    ),
    PhaseSpec(
        IMMERSION,
        "Deep Immersion",
        "깊은 몰입",
        "The long middle of the session. The carrier and the slow rhythm take over while the guide "
        "steps back, and there is nothing to follow but the sound.",
        "세션의 긴 본 구간입니다. 주파수와 느린 리듬이 앞으로 나오고 안내는 물러납니다. "
        "따라 할 것은 없고, 소리만 남습니다.",
        "sound only · slow rhythm",
        "소리에 맡기기",
        17,
        # champagne gold with warm amber
        ((11, 9, 10), (50, 37, 20), (172, 136, 78), (248, 230, 188)),
    ),
    PhaseSpec(
        REST,
        "Integration & Rest",
        "안착과 깊은 휴식",
        "Land what the session has done: the body kept heavy and warm, the sound left open, "
        "and sleep allowed to arrive on its own.",
        "세션이 남긴 것을 몸에 안착시킵니다. 몸은 무겁고 따뜻하게, 소리는 열린 채로 두고, "
        "잠은 스스로 오게 합니다.",
        "land · rest · sleep",
        "잠으로 넘기기",
        8,
        # deep indigo / violet dark
        ((12, 6, 30), (40, 20, 70), (104, 70, 148), (214, 198, 242)),
    ),
)

_PHASE_BY_KEY = {phase.key: phase for phase in PHASES}


def phase_palette(key: str) -> tuple[tuple[int, int, int], ...]:
    """The night palette a phase is graded in."""
    return _PHASE_BY_KEY[key].palette


@dataclass(frozen=True)
class StageSpec:
    """One episode of the eight-part series."""

    index: int
    key: str
    en_title: str
    ko_title: str
    en_intent: str
    ko_intent: str
    en_short: str
    ko_short: str
    en_guide: str
    ko_guide: str
    en_opening: str
    en_closing: str


SERIES: tuple[StageSpec, ...] = (
    StageSpec(
        1,
        SOMATIC,
        "Somatic Awareness",
        "몸의 긴장·막힘 인식",
        "Notice what the body is holding - the tight jaw, the braced shoulders, the fatigue "
        "that has not been named yet. Nothing is fixed here; it is only felt.",
        "몸이 어디를 붙들고 있는지 먼저 알아차립니다. 굳은 턱, 올라간 어깨, 아직 이름 붙지 않은 피로까지. "
        "여기서는 고치지 않고, 그저 느끼기만 합니다.",
        "notice · name · allow",
        "알아차리기",
        "Guide awareness only: name what the body holds, no fixing, no diagnosis. "
        "Ask nothing of the listener but noticing.",
        "알아차리기만 안내: 몸이 붙들고 있는 것을 말해 주고, 고치거나 진단하지 말 것.",
        "Before anything changes, just notice what you are carrying. The jaw. The shoulders. "
        "The place behind your eyes.",
        "Nothing here needs fixing. Noticing is the whole of this step, and it has already begun.",
    ),
    StageSpec(
        2,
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
        "Notice where the grip is, and let the out-breath be longer than the in-breath.",
        "What has loosened stays loose. You do not have to hold it back in place.",
    ),
    StageSpec(
        3,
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
        "Let the alarm switch off. Slower breathing, heavier limbs, warmth where you are held.",
        "The body is no longer bracing for something that is not coming. Let it stay that way.",
    ),
    StageSpec(
        4,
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
        "Rinse the leftover sentences of the day away, the way clear water moves over a stone.",
        "The inner space is clean and quiet, and nothing here needs to be solved.",
    ),
    StageSpec(
        5,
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
        "Rest your attention on the tone and the slow rhythm underneath it, and let the body follow.",
        "The sound has become the pace you keep. Stay with it as long as you like.",
    ),
    StageSpec(
        6,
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
        "Set down doubt and urgency. There is nothing to check, and nothing to reach for.",
        "Open, without reaching. That is the whole posture, and you can keep it while you sleep.",
    ),
    StageSpec(
        7,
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
        "Picture, very simply, the thing you would like to receive, as if it had quietly been on its way.",
        "Let the picture go and let it settle. The tone keeps going, and you can simply sleep.",
    ),
    StageSpec(
        8,
        INTEGRATE,
        "Deep Integration & Sleep",
        "완전한 통합과 수면",
        "The imprinted state is left to settle into the body, and the session hands over "
        "to complete rest and deep sleep.",
        "각인된 상태가 몸에 안착하도록 그대로 둡니다. 이제 온전한 휴식과 깊은 잠으로 넘깁니다.",
        "settle · deep sleep",
        "통합과 수면",
        "Guide integration: let it settle, encourage sleep, nothing more to do. "
        "No promises about what will happen tomorrow.",
        "통합 안내: 그대로 두고 잠으로 이어지게. 내일의 결과를 약속하지 말 것.",
        "Nothing more needs to be done tonight. Let what has settled stay settled.",
        "Sleep now. Tomorrow can take care of itself.",
    ),
)

SERIES_COUNT = len(SERIES)
SERIES_ORDER = tuple(stage.key for stage in SERIES)

_BY_INDEX = {stage.index: stage for stage in SERIES}
_BY_KEY = {stage.key: stage for stage in SERIES}

# Compatibility views (older callers/scripts imported these dictionaries).
PHASE_TITLES = {stage.key: (stage.en_title, stage.ko_title) for stage in SERIES}
PHASE_INTENT = {stage.key: (stage.en_intent, stage.ko_intent) for stage in SERIES}
PHASE_GUIDE_HINT = {stage.key: (stage.en_guide, stage.ko_guide) for stage in SERIES}


def series_stage(value: int | str | StageSpec | None = None) -> StageSpec:
    """Resolve ``1``..``8`` (or a stage key) to the episode it names.

    ``None`` resolves to Stage 1: an episode is always *one* step, never the whole arc.
    """
    if isinstance(value, StageSpec):
        return value
    if value is None or value == "":
        return SERIES[0]
    if isinstance(value, int) or str(value).strip().isdigit():
        index = int(value)
        if index in _BY_INDEX:
            return _BY_INDEX[index]
        raise ValueError(f"Stage must be 1..{SERIES_COUNT}, got {value!r}")
    key = str(value).strip().lower()
    if key in _BY_KEY:
        return _BY_KEY[key]
    raise ValueError(
        f"Unknown stage {value!r}. Choose 1..{SERIES_COUNT} or one of: {', '.join(SERIES_ORDER)}."
    )


def next_stage(value: int | str | None = None) -> StageSpec | None:
    """The episode after this one, or ``None`` when this is the last of the series."""
    stage = series_stage(value)
    return _BY_INDEX.get(stage.index + 1)


def stage_label(stage: StageSpec | int | str, language: str = "English") -> str:
    """``Stage 1/8 · Somatic Awareness`` (localised)."""
    stage = series_stage(stage)
    ko = str(language).lower().startswith("ko")
    title = stage.ko_title if ko else stage.en_title
    head = "단계" if ko else "Stage"
    return f"{head} {stage.index}/{SERIES_COUNT} · {title}"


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

    Every phase keeps at least one snap unit, and the last phase always ends on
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
    """Rounding unit for the phase boundaries: seconds, 5 s, 30 s or a minute."""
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
    """The three phases laid across ``duration`` seconds, in order, without gaps.

    A 30 minute film splits 5 / 17 / 8 into ``00:00``, ``05:00`` and ``22:00``.
    Long sessions round to clean boundaries (a minute from 30 min up, 30 s from
    15 min, 10 s from 5 min) so the chapters read like a produced session.
    """
    duration = int(round(float(duration)))
    if duration <= 0:
        raise ValueError("duration must be positive")
    ko = str(language).lower().startswith("ko")
    weights = [phase.weight for phase in PHASES]

    if duration < len(PHASES):
        bounds = [0] + [min(i + 1, duration) for i in range(len(PHASES))]
    else:
        snap = max(1, min(_snap_for(duration), duration // len(PHASES)))
        bounds = _split_bounds(duration, weights, snap)

    phases: list[Phase] = []
    for index, spec in enumerate(PHASES, start=1):
        title = (f"파트 {index} · {spec.ko_title}" if ko
                 else f"Phase {index} · {spec.en_title}")
        phases.append(Phase(
            key=spec.key,
            title=title,
            start=bounds[index - 1],
            end=bounds[index],
            intent=spec.ko_intent if ko else spec.en_intent,
            number=index,
            short=spec.ko_short if ko else spec.en_short,
        ))
    return phases


def phase_by_key(phases: list[Phase], key: str) -> Phase | None:
    """The phase carrying ``key`` (``None`` when the list is empty)."""
    for phase in phases:
        if phase.key == key:
            return phase
    return None


def phase_boundary(duration: int) -> int:
    """Where the rest phase begins - what used to be "phase two"."""
    rest = phase_by_key(build_phases(duration), REST)
    return rest.start if rest else int(duration)


def default_reset_script(frequency: float, theme: str = "Sleep",
                         stage: int | str | None = None) -> str:
    """~170 words: the guided opening over the grounding phase.

    Shared scaffolding (settle, breathe, the sound underneath) with the episode's own
    line at the point where it matters, so Stage 1 opens on noticing and Stage 7 opens
    on receiving rather than on the same generic calm.
    """
    episode = series_stage(stage)
    return (
        "Welcome. Let your body find a comfortable place to rest. "
        "There is nothing to do for a while, and nothing to get right. "
        f"This is step {episode.index} of eight: {episode.en_title}. "
        f"{episode.en_opening} "
        "Now let the out-breath be longer than the in-breath, and let the grip start to open. "
        "Breathe in through your nose. And a long, easy out, as if you were setting something down. "
        "Again. In. And out. Each exhale takes a little of the weight with it. "
        "Feel the bed, the chair or the floor holding you up, and let it do the work. "
        "The sound underneath is a quiet tone with a soft binaural layer, and a rhythm that slows as you do. "
        "You do not have to follow it. "
        "If your mind wanders, that is fine. Come back to the sound, and to the next slow breath. "
        "The shoulders soften once more. The breath slows on its own. "
        f"{episode.en_closing} "
        "From here the sound carries you: nothing to follow, and you can sleep through any of it."
    )


def default_encode_script(frequency: float, theme: str = "Abundance",
                          stage: int | str | None = None) -> str:
    """~90 words: the soft cue as the rest phase opens."""
    episode = series_stage(stage)
    closing = (
        "The tone will keep going. You can stop listening, and simply sleep."
        if episode.index >= 7 else
        "The tone will keep going and there is nothing left to do. Let sleep come on its own."
    )
    return (
        "Now that the space is clear, stay with this open feeling. "
        "Nothing needs to be forced, and nothing needs to be checked. "
        "Picture, very simply, the thing you would like to receive - "
        "a day that goes easily, an opportunity that finds you, a life that feels lighter. "
        "Imagine it as already natural, as if it had quietly been on its way. "
        "Let your body respond as if it were true: the chest, the hands, the breath. "
        "Then let the picture go and let it settle into you. "
        f"{episode.en_closing} "
        f"{closing}"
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
    stage: int | str | None = None,
    guided: bool = True,
) -> str:
    """Compose a YouTube description: three timestamped phases, one step of eight.

    ``guided`` says whether the film actually carries a voice-over. Without one the
    description promises no narration and points at the on-screen cards instead
    (``Visual stage cards guide you gently``), so the text never contradicts the film.
    """
    ko = str(language).lower().startswith("ko")
    total = duration or (phases[-1].end if phases else 0)
    tags = hashtags or []
    episode = series_stage(stage)
    rest = phase_by_key(phases, REST)
    upcoming = next_stage(episode)
    lines: list[str] = [title.strip(), ""]

    if ko:
        lines.append(f"여덟 편이 하나의 프로토콜입니다. 이 영상은 {episode.index}번째, "
                     f"{episode.ko_title} 단계입니다.")
        lines.append(ARC_KO)
        lines.append("영상 안은 도입 → 본 세션 → 안착, 세 구간으로만 나뉩니다.")
        if guided:
            lines.append("안내 음성은 앞 구간에만 있고, 이후에는 소리만 흐릅니다.")
        else:
            lines.append("음성 안내는 없습니다. 화면의 단계 카드가 부드럽게 안내하고, 이후에는 소리만 흐릅니다.")
        lines.append("")
        for phase in phases:
            lines.append(f"{timestamp(phase.start)}  {phase.title}")
            lines.append(f"    {phase.intent}")
            lines.append("")
        lines.append(f"{episode.index}/{SERIES_COUNT} · {episode.ko_title}")
        lines.append(f"    {episode.ko_intent}")
        lines.append("")
        if upcoming:
            lines.append(f"다음 단계 · {upcoming.index}/{SERIES_COUNT} · {upcoming.ko_title}")
            lines.append(f"    {upcoming.ko_intent}")
        else:
            lines.append("여덟 번째이자 마지막 단계입니다. 처음부터 다시 시작하고 싶을 때 "
                         f"{SERIES[0].index}/{SERIES_COUNT} · {SERIES[0].ko_title}로 돌아오세요.")
        lines.append("")
        lines.append("듣는 방법")
        if headphones:
            lines.append("• 이어폰이나 헤드폰을 권합니다. 좌우 귀에 아주 조금 다른 주파수가 들어가는 바이노럴 비트가 들어 있습니다.")
        lines.append("• 볼륨은 '겨우 들리는 정도'로 낮게 두세요. 크게 들을수록 편안하지 않습니다.")
        if guided:
            lines.append("• 누워서, 조명을 낮추고 들으세요. 안내가 끝난 뒤에는 아무것도 따라 하지 않아도 됩니다.")
        else:
            lines.append("• 누워서, 조명을 낮추고 들으세요. 화면의 단계 카드가 안내하고, 따라 할 것은 없습니다.")
        if rest:
            lines.append(f"• 안착·휴식 구간만 듣고 싶다면 {timestamp(rest.start)}로 이동하세요.")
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
        lines.append(f"Eight films, one protocol. This is Stage {episode.index} of {SERIES_COUNT}: "
                     f"{episode.en_title}.")
        lines.append(ARC_EN)
        lines.append("Inside the film there are three phases: grounding, deep immersion, then rest.")
        if guided:
            lines.append("The opening is spoken softly; after that the sound is left open.")
        else:
            lines.append("No voice-over in this film. Visual stage cards guide you gently; "
                         "the rest is sound.")
        lines.append("")
        for phase in phases:
            lines.append(f"{timestamp(phase.start)}  {phase.title}")
            lines.append(f"    {phase.intent}")
            lines.append("")
        lines.append(f"STAGE {episode.index} OF {SERIES_COUNT} · {episode.en_title.upper()}")
        lines.append(f"    {episode.en_intent}")
        lines.append("")
        if upcoming:
            lines.append(f"NEXT · STAGE {upcoming.index}/{SERIES_COUNT} · {upcoming.en_title.upper()}")
            lines.append(f"    {upcoming.en_intent}")
        else:
            lines.append("This closes the protocol. Start again at Stage 1/8 whenever you need it.")
        lines.append("")
        lines.append("HOW TO LISTEN")
        if headphones:
            lines.append("• Headphones recommended - the binaural layer gives each ear a slightly different frequency.")
        lines.append("• Keep the volume low, just audible. Louder is not more effective.")
        if guided:
            lines.append("• Lie down, lights low. After the intro there is nothing to follow; let it play.")
        else:
            lines.append("• Lie down, lights low. The phase cards mark the way; there is nothing to do.")
        if rest:
            lines.append(f"• Want only the rest phase? Skip to {timestamp(rest.start)}.")
        lines.append("• If you fall asleep, leave it running. The session continues on its own.")
        lines.append("")
        if disclaimer:
            lines.append("This is a rest and sleep soundscape, not medical treatment. "
                         "It makes no health or financial promises. If you feel uncomfortable, stop and rest.")
            lines.append("")
        length_text = f"{total}-second" if total < 60 else timestamp(total)
        intro = (f"Stage {episode.index} of {SERIES_COUNT} - a {length_text} session of "
                 f"{int(round(frequency))} Hz with a soft {binaural_hz:g} Hz binaural layer "
                 f"under {ambience} ambience.")
        lines.append(intro)
        if tags:
            lines.append("")
            lines.append(" ".join(tag if str(tag).startswith("#") else f"#{tag}" for tag in tags))
        return "\n".join(lines).strip() + "\n"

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
    """Narration windows: the guided opening and the optional rest-phase cue."""
    cues: list[tuple[float, float, str]] = []
    reset_len = min(float(reset_seconds), max(20.0, duration * 0.25))
    cues.append((0.0, reset_len, GROUNDING))
    rest = phase_by_key(phases, REST)
    if include_encode_cue and rest is not None:
        start = float(rest.start) + 4.0
        if start + 5.0 < duration:
            cues.append((start, min(float(encode_seconds), duration - start - 2.0), REST))
    return cues
