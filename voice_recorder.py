import base64
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components


BUILD_DIR = (
    Path(__file__).resolve().parent
    / "mic_recorder_component"
    / "frontend"
    / "build"
)

if not BUILD_DIR.exists():
    raise RuntimeError("Microphone component frontend is missing.")

_component_func = components.declare_component(
    "my_ai_chatbot_mic_recorder",
    path=str(BUILD_DIR)
)


def mic_recorder(
    start_prompt="Start recording",
    stop_prompt="Stop recording",
    just_once=False,
    use_container_width=False,
    format="webm",
    callback=None,
    args=(),
    kwargs=None,
    key=None
):
    state = st.session_state

    if "_last_mic_recorder_audio_id" not in state:
        state["_last_mic_recorder_audio_id"] = 0

    if kwargs is None:
        kwargs = {}

    if key and key + "_output" not in state:
        state[key + "_output"] = None

    component_value = _component_func(
        start_prompt=start_prompt,
        stop_prompt=stop_prompt,
        use_container_width=use_container_width,
        format=format,
        key=key,
        default=None
    )

    new_output = False

    if component_value is None:
        output = None
    else:
        audio_id = component_value["id"]

        new_output = (
            audio_id > state["_last_mic_recorder_audio_id"]
        )

        if new_output or not just_once:
            output = {
                "bytes": base64.b64decode(
                    component_value["audio_base64"]
                ),
                "sample_rate": component_value["sample_rate"],
                "sample_width": component_value["sample_width"],
                "format": component_value["format"],
                "id": audio_id
            }

            state["_last_mic_recorder_audio_id"] = audio_id
        else:
            output = None

    if key:
        state[key + "_output"] = output

    if new_output and callback:
        callback(*args, **kwargs)

    return output
