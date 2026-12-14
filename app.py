"""Streamlit UI for Namana: Everyday Voice Assistant."""

from __future__ import annotations

import streamlit as st

from namana.controllers.assistant_controller import NamanaAssistant
from namana.services.care_service import check_missed_checkin
from namana.services.document_service import extract_text_from_image, summarize_for_speech
from namana.services.storage_factory import get_storage
from namana.services.voice_service import synthesize_speech, transcribe_audio_bytes

st.set_page_config(page_title="Namana — Everyday Voice Assistant", layout="wide")

if "storage" not in st.session_state:
    st.session_state.storage = get_storage()
if "assistant" not in st.session_state:
    st.session_state.assistant = NamanaAssistant(storage=st.session_state.storage)
if "messages" not in st.session_state:
    st.session_state.messages = []

assistant: NamanaAssistant = st.session_state.assistant
storage: NamanaStorage = st.session_state.storage

st.title("Namana — Everyday Voice Assistant")
st.caption("Speak or type naturally. Namana repeats what it understood and asks for confirmation before acting.")

col_lang, col_lat, col_lon = st.columns([1, 1, 1])
with col_lang:
    voice_lang = st.selectbox("Voice Language", ["en-US", "fr-FR"], index=0)
with col_lat:
    user_lat = st.number_input("Latitude", value=-18.908444, format="%.6f")
with col_lon:
    user_lon = st.number_input("Longitude", value=47.476434, format="%.6f")

col_chat, col_data = st.columns([3, 2])

with col_chat:
    st.subheader("Conversation")

    # Voice input
    audio_file = st.audio_input("Speak your request") if hasattr(st, "audio_input") else None
    if audio_file is not None:
        transcript = transcribe_audio_bytes(audio_file.getvalue(), language=voice_lang)
        if transcript:
            st.info(f"Heard: {transcript}")
            reply = assistant.handle_message(transcript, lat=user_lat, lon=user_lon)
            st.session_state.messages.append(("user", transcript))
            st.session_state.messages.append(("assistant", reply.text))
        else:
            st.warning("Could not transcribe audio. You can type your request below.")

    # Text input
    user_input = st.chat_input("Ask Namana (e.g., 'Remind me to call mom tomorrow at 6 p.m.')")
    if user_input:
        reply = assistant.handle_message(user_input, lat=user_lat, lon=user_lon)
        st.session_state.messages.append(("user", user_input))
        st.session_state.messages.append(("assistant", reply.text))

    # Render chat history
    for role, content in st.session_state.messages:
        with st.chat_message(role):
            st.write(content)

    # Confirmation buttons if an action is pending
    if assistant.pending_action is not None:
        st.warning(f"Pending confirmation: **{assistant.pending_action.summary}**")
        c1, c2 = st.columns(2)
        if c1.button("Approve", use_container_width=True):
            reply = assistant.confirm_pending_action(approved=True)
            st.session_state.messages.append(("assistant", reply.text))
            st.rerun()
        if c2.button("Cancel", use_container_width=True):
            reply = assistant.confirm_pending_action(approved=False)
            st.session_state.messages.append(("assistant", reply.text))
            st.rerun()

    # Speak last assistant reply
    if st.session_state.messages and st.session_state.messages[-1][0] == "assistant":
        tts_lang = "fr" if voice_lang.startswith("fr") else "en"
        audio_bytes = synthesize_speech(st.session_state.messages[-1][1], lang=tts_lang)
        if audio_bytes:
            st.audio(audio_bytes, format="audio/mp3", autoplay=True)

with col_data:
    st.subheader("Saved Data")
    state = storage.get_state()
    tab_rem, tab_care, tab_bill, tab_shop, tab_obj, tab_hist = st.tabs(
        ["Reminders & Notes", "Elderly Care", "Read Bill / Message", "Shopping List", "My Objects", "History"]
    )

    with tab_rem:
        st.markdown("**Reminders**")
        for r in state["reminders"]:
            st.write(f"- {r['text']} ({r['when']})")
        st.markdown("**Notes**")
        for n in state["notes"]:
            st.write(f"- {n['text']}")

    with tab_care:
        st.markdown("**Medications**")
        for m in state.get("medications", []):
            st.write(f"- {m['medicine']} ({m['schedule']})")
        st.markdown("**Daily Check-in Status**")
        if st.button("Check Missed Check-in"):
            alert = check_missed_checkin(storage)
            st.info(alert["message"])

    with tab_bill:
        uploaded_bill = st.file_uploader("Upload a photographed bill or message", type=["png", "jpg", "jpeg"])
        if uploaded_bill is not None:
            extracted = extract_text_from_image(uploaded_bill.getvalue())
            if extracted:
                summary = summarize_for_speech(extracted)
                st.write(summary["message"])
                audio = synthesize_speech(summary["message"])
                if audio:
                    st.audio(audio, format="audio/mp3")
            else:
                st.warning("OCR is not available or no text was detected.")

    with tab_shop:
        for item in state["shopping_list"]:
            st.write(f"- {item['item']} (x{item['quantity']})")

    with tab_obj:
        for obj in state["objects"]:
            st.write(f"- **{obj['object']}**: {obj['location']}")

    with tab_hist:
        for h in reversed(state["history"][-10:]):
            status = "[OK]" if h["confirmed"] else "[CANCELLED]"
            st.write(f"{status} `{h['intent']}` — {h['user_input']}")
