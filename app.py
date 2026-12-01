import streamlit as st

from short_factory.audio import AMBIENCE_PRESETS
from short_factory.config import load_config
from short_factory.formats import FORMATS, get_format
from short_factory.generator import ShortFactory
from short_factory.longform import SERIES_COUNT, stage_label
from short_factory.presets import FREQUENCY_PRESETS, THEME_PRESETS

st.set_page_config(page_title="SynchroVault Short Factory", page_icon="◈", layout="wide")

st.markdown(
    """
<style>
.block-container {max-width: 1240px; padding-top: 2rem;}
.hero {padding: 1.5rem 0 1rem;}
.hero h1 {font-size: 2.5rem; margin-bottom: .25rem; letter-spacing: -.04em;}
.hero p {color: #777; font-size: 1.05rem;}
.metric-card {border: 1px solid #e8e8e8; border-radius: 18px; padding: 16px; min-height: 112px;}
.small {color:#777; font-size:.85rem;}
</style>
""",
    unsafe_allow_html=True,
)

st.markdown(
    '<div class="hero"><h1>◈ SynchroVault Short Factory</h1>'
    "<p>AI creative brief → night-graded visual → rain / water ambience + frequency → "
    "guided narration → 9:16 Short or 16:9 long-form</p></div>",
    unsafe_allow_html=True,
)

config = load_config()

with st.sidebar:
    st.header("FORMAT")
    format_key = st.radio(
        "Canvas",
        options=list(FORMATS),
        format_func=lambda key: FORMATS[key].label,
        index=0,
        horizontal=False,
    )
    spec = get_format(format_key)

    duration_seconds = st.selectbox(
        "Length",
        options=list(spec.durations),
        index=0,
        format_func=spec.duration_label,
    )

    st.divider()
    st.header("SOUND")
    ambience = st.selectbox(
        "Ambience bed", options=list(AMBIENCE_PRESETS), index=0,
        help="Rain / water carry the mix; the frequency and binaural layer sit underneath.",
    )
    tone_level = st.slider(
        "Frequency prominence", 0.0, 1.0, 0.06, 0.01,
        help="0 = ambience only, 1 = the tone as loud as the bed. Low values are easier on the ear.",
    )

    st.divider()
    st.header("CREATIVE")
    frequency = st.selectbox("Frequency", list(FREQUENCY_PRESETS.keys()), index=1)
    theme = st.selectbox("Theme", list(THEME_PRESETS.keys()), index=0)
    language = st.selectbox("Language", ["English", "Korean"], index=0)
    count = st.slider("Number of renders", 1, 10, 1)
    st.divider()
    generate_visual = st.checkbox("AI Visual", value=True)
    use_tts = st.checkbox("AI Voice / TTS", value=True)
    if spec.is_longform:
        stage_index = st.selectbox(
            "Series stage", options=list(range(1, SERIES_COUNT + 1)), index=0,
            format_func=lambda index: stage_label(index),
            help="Each long-form film is one episode of the eight-part protocol. "
                 "Inside the film there are three phases, each in its own night palette.",
        )
        guide_narration = st.checkbox("Guided opening (1-2 min voice)", value=True)
    else:
        stage_index = None
        guide_narration = True
    st.caption(
        "Without an API key the factory falls back to the local script and the procedural night visual, "
        "so a render still comes out."
    )

preset = FREQUENCY_PRESETS[frequency]

c1, c2, c3, c4 = st.columns(4)
for col, label, value in [
    (c1, "CANVAS", f"{spec.width}×{spec.height} · {spec.aspect_ratio}"),
    (c2, "LENGTH", spec.duration_label(duration_seconds)),
    (c3, "FREQUENCY", f"{frequency} Hz"),
    (c4, "BED", ambience.replace(" (reference mix)", "")),
]:
    with col:
        st.markdown(
            f'<div class="metric-card"><div class="small">{label}</div><b>{value}</b></div>',
            unsafe_allow_html=True,
        )

if spec.is_longform:
    st.info(
        "Long-form renders one seamless loop clip per phase and stream-copies it across the film, so a 30 or "
        "60 minute session finishes in minutes. The film runs in three phases - Opening & Grounding, Deep "
        "Immersion, Integration & Rest - in midnight blue, warm amber and deep indigo, dissolved into each "
        "other at 05:00 and 22:00. Each film is one episode (Stage N/8) of the eight-part series, and the "
        "YouTube description carries the three timestamps plus the next step."
    )
else:
    st.caption(
        "Recommended first test: 888 Hz × Abundance × 30 sec × AI Visual + AI Voice."
    )

st.divider()

if st.button("GENERATE PACK", type="primary", use_container_width=True):
    factory = ShortFactory(config)
    progress = st.progress(0)
    status = st.empty()
    results = []

    for i in range(count):
        status.write(
            f"Rendering {i + 1}/{count}: brief → visual → loop clip → ambience → narration → captions → render"
        )
        try:
            result = factory.generate(
                frequency=frequency,
                theme=theme,
                duration=duration_seconds,
                language=language,
                generate_visual=generate_visual,
                variant=i + 1,
                use_tts=use_tts,
                format_key=spec.key,
                ambience=ambience,
                tone_level=tone_level,
                guide_narration=guide_narration,
                stage=stage_index,
            )
            results.append(result)
        except Exception as exc:
            st.error(f"Render #{i + 1} failed: {exc}")
        progress.progress((i + 1) / count)

    if results:
        status.success(f"Generated {len(results)} render(s).")
        for result in results:
            quality = result.get("quality", {})
            st.subheader(result["title"])
            st.video(str(result["video_path"]))
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Overall", quality.get("overall", "—"))
            m2.metric("Hook" if not spec.is_longform else "Structure",
                      quality.get("hook", quality.get("structure", "—")))
            m3.metric("Pacing", quality.get("pacing", "—"))
            m4.metric("Loop" if not spec.is_longform else "Safety",
                      quality.get("loop", quality.get("safety", "—")))
            st.download_button(
                "Download MP4",
                data=result["video_path"].read_bytes(),
                file_name=result["video_path"].name,
                mime="video/mp4",
                key=result["video_path"].name,
            )
            with st.expander("Creative brief / metadata", expanded=spec.is_longform):
                st.json({k: v for k, v in result["brief"].items() if k != "youtube_description"})
            description = result.get("description") or result["brief"].get("youtube_description")
            if description:
                st.text_area("YouTube description", description, height=260)
                st.download_button(
                    "Download description (.txt)",
                    data=description,
                    file_name=result["video_path"].stem + "_description.txt",
                    mime="text/plain",
                    key="desc_" + result["video_path"].name,
                )
    else:
        status.error("Nothing was generated. Check the error above.")
else:
    st.info(
        "Tip: for sleep content keep the frequency low in the mix (0.05-0.1) and let the bed carry the tone."
    )
