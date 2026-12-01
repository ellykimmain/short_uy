"""The long-form blueprint: two phases, a timestamped description, guide scripts.

Reference channels in this niche (@브레인소다 and similar) do not publish an hour of
undifferentiated tone. They publish a *session* in two stages:

1. **Nervous System Reset · Parasympathetic Calm** - the first stretch downshifts
   the body: slow breathing, rain and a warm low pad, no demands.
2. **Abundance & Luck Encoding** - once settled, the tone and a soft binaural beat
   hold an open, receptive state while the listener pictures what they want to
   receive.

This module owns that plan so the title, the YouTube description (with real
timestamps derived from the actual duration) and the guide narration all agree.
"""

from __future__ import annotations

from dataclasses import dataclass

RESET = "reset"
ENCODE = "encode"

PHASE_TITLES = {
    RESET: ("Nervous System Reset · Parasympathetic Calm",
            "자율신경 안정 · 긴장 완화와 깊은 호흡"),
    ENCODE: ("Abundance & Luck Encoding",
             "행운과 풍요 인코딩"),
}

PHASE_INTENT = {
    RESET: (
        "The body comes out of alert mode: long exhales, rain and a warm low pad, "
        "nothing to follow or achieve.",
        "몸이 긴장 모드에서 내려옵니다. 긴 날숨, 빗소리와 따뜻한 저음 패드, 따라 할 것도 이룰 것도 없습니다.",
    ),
    ENCODE: (
        "With the nervous system settled, the frequency and a gentle binaural beat "
        "hold a calm, open state while you picture what you want to receive.",
        "자율신경이 가라앉은 상태에서 주파수와 은은한 바이노럴 비트가 열린 느낌을 유지합니다. 받고 싶은 것을 조용히 그려 보세요.",
    ),
}

PHASE_GUIDE_HINT = {
    RESET: (
        "Guide a body downshift: slower exhale than inhale, jaw and shoulders loose, "
        "noticing weight and warmth. No promises, no medical claims.",
        "긴장을 내려놓는 안내: 날숨을 길게, 턱과 어깨를 풀고, 무게와 온기를 느끼게. 약속이나 의학적 효능 주장은 금지.",
    ),
    ENCODE: (
        "Guide a gentle encoding: imagine receiving what you want as already possible, "
        "with gratitude and no urgency. Avoid guaranteeing luck, money or health.",
        "부드러운 인코딩 안내: 원하는 것이 이미 가능한 것처럼 받아들이는 상상을, 조급함 없이 감사와 함께. 행운·돈·건강을 보장하지 말 것.",
    ),
}


@dataclass(frozen=True)
class Phase:
    key: str
    title: str
    start: int
    end: int
    intent: str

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


def phase_boundary(duration: int) -> int:
    """Where the reset ends and the encoding begins.

    One third of the film (rounded to the minute for long sessions), so a 30
    minute session splits at 10:00 - the shape the reference channels use.
    """
    duration = int(duration)
    if duration < 120:
        return max(1, int(round(duration * 0.4)))
    if duration <= 900:
        boundary = max(60, int(round(duration / 3.0 / 10.0)) * 10)
        return min(boundary, duration - 60)
    boundary = int(round(duration / 3.0 / 60.0)) * 60
    boundary = max(300, boundary)
    return min(boundary, duration - 300)


def build_phases(duration: int, language: str = "English") -> list[Phase]:
    ko = str(language).lower().startswith("ko")
    boundary = phase_boundary(duration)
    titles = {key: (value[1] if ko else value[0]) for key, value in PHASE_TITLES.items()}
    intents = {key: (value[1] if ko else value[0]) for key, value in PHASE_INTENT.items()}
    return [
        Phase(RESET, titles[RESET], 0, boundary, intents[RESET]),
        Phase(ENCODE, titles[ENCODE], boundary, int(duration), intents[ENCODE]),
    ]


def default_reset_script(frequency: float, theme: str = "Sleep") -> str:
    """~150 words: about 100 seconds at the slow pace the TTS voice uses."""
    return (
        "Welcome. Let your body find a comfortable place to rest. "
        "There is nothing to do for a while, and nothing to get right. "
        "Soften your jaw. Let your shoulders drop away from your ears. "
        "Breathe in through your nose, and let the out-breath be longer than the in-breath. "
        "Again. In. And a long, easy out. "
        "Notice where your body is being held up - the bed, the chair, the floor - and let it carry you. "
        "Feel the weight of your arms, the warmth of your hands. "
        "If your mind wanders, that is fine. Just come back to the sound of the rain, "
        "and to the next slow breath. "
        "The sound you hear underneath is a gentle tone with a soft binaural layer, "
        "and the longer you rest here, the more your body remembers how to be quiet. "
        "Let the shoulders soften once more. Let the breath slow on its own."
    )


def default_encode_script(frequency: float, theme: str = "Abundance") -> str:
    """~70 words: about 45-55 seconds."""
    return (
        "Now that the body is quiet, stay with this open feeling. "
        "Nothing needs to be forced. "
        "Picture, very simply, the thing you would like to receive - "
        "a day that goes easily, an opportunity that finds you, a life that feels lighter. "
        "Imagine it already possible, and let your body respond as if it were true. "
        "Breathe in that feeling. Let it settle into your chest and your hands. "
        "Then let the picture go, and simply rest in the calm that remains. "
        "The tone will keep going. You can stop listening and just sleep."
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
    """Compose a YouTube description with the two stages and listening guidance."""
    ko = str(language).lower().startswith("ko")
    total = duration or (phases[-1].end if phases else 0)
    tags = hashtags or []
    lines: list[str] = [title.strip(), ""]

    if ko:
        lines.append("두 단계로 이어지는 세션입니다. 앞부분만 안내 음성이 있고, 이후에는 소리만 흐릅니다.")
        lines.append("")
        for phase in phases:
            lines.append(f"{timestamp(phase.start)}–{timestamp(phase.end)}  {phase.title}")
            lines.append(f"    {phase.intent}")
            lines.append("")
        lines.append("듣는 방법")
        if headphones:
            lines.append("• 이어폰이나 헤드폰을 권합니다. 좌우 귀에 아주 조금 다른 주파수가 들어가는 바이널 비트가 들어 있습니다.")
        lines.append("• 볼륨은 '겨우 들리는 정도'로 낮게 두세요. 크게 들을수록 편안하지 않습니다.")
        lines.append("• 누워서, 조명을 낮추고 들으세요. 안내가 끝난 뒤에는 아무것도 따라 하지 않아도 됩니다.")
        lines.append(f"• 인코딩 구간만 듣고 싶다면 {timestamp(phases[-1].start)}로 이동하세요.")
        lines.append("• 잠이 들면 그대로 두세요. 영상은 자동으로 이어집니다.")
        lines.append("")
        if disclaimer:
            lines.append("이 영상은 휴식과 수면을 돕기 위한 사운드입니다. 의학적 치료나 효능을 보장하지 않으며, "
                         "몸이 불편하면 듣기를 멈추고 쉬세요.")
            lines.append("")
        length_text = f"{total}초" if total < 60 else timestamp(total)
        intro = (f"{int(round(frequency))} Hz와 바이널 {binaural_hz:g} Hz, "
                 f"{ambience} 앰비언스를 {length_text} 동안 이어 붙인 세션입니다.")
    else:
        lines.append("A two-stage session. The opening minutes are guided; after that the sound is left open.")
        lines.append("")
        for phase in phases:
            lines.append(f"{timestamp(phase.start)}–{timestamp(phase.end)}  {phase.title}")
            lines.append(f"    {phase.intent}")
            lines.append("")
        lines.append("HOW TO LISTEN")
        if headphones:
            lines.append("• Headphones recommended - the binaural layer gives each ear a slightly different frequency.")
        lines.append("• Keep the volume low, just audible. Louder is not more effective.")
        lines.append("• Lie down, lights low. After the intro there is nothing to follow; let it play.")
        lines.append(f"• Want only the encoding stage? Skip to {timestamp(phases[-1].start)}.")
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
    """Narration windows: the guided opening and the optional phase-two cue."""
    cues: list[tuple[float, float, str]] = []
    reset_len = min(float(reset_seconds), max(20.0, duration * 0.25))
    cues.append((0.0, reset_len, RESET))
    if include_encode_cue and phases and len(phases) > 1:
        start = float(phases[1].start) + 4.0
        length = float(encode_seconds)
        if start + 5.0 < duration:
            cues.append((start, min(length, duration - start - 2.0), ENCODE))
    return cues
