import os
import re
from pathlib import Path

import requests
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError


ROOT_DIR = Path(__file__).resolve().parent
RESOURCES_DIR = ROOT_DIR / "resources"
LOGO_PATH = ROOT_DIR / "assets" / "policy-svgrepo-com.svg"
POLICY_FILES = sorted(
    {*ROOT_DIR.glob("*.pdf"), *RESOURCES_DIR.glob("*.pdf")},
    key=lambda path: path.name.casefold(),
)

try:
    API_BASE_URL = st.secrets["API_BASE_URL"]
except (KeyError, StreamlitSecretNotFoundError):
    API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
API_BASE_URL = API_BASE_URL.rstrip("/")
ASK_URL = f"{API_BASE_URL}/ask"
HEALTH_URL = f"{API_BASE_URL}/health"

st.set_page_config(
    page_title="HR Policy Assistant",
    page_icon="🛡️",
    layout="wide",
)

st.markdown(
    """
    <style>
    .stApp {
        background:
            radial-gradient(ellipse at 12% 0%, rgba(86, 108, 255, .16), transparent 38%),
            radial-gradient(ellipse at 92% 18%, rgba(0, 211, 190, .10), transparent 32%),
            #0b1020;
        color: #edf1ff;
    }
    [data-testid="stHeader"] { background: transparent; }
    .block-container {
        max-width: 1100px;
        padding-top: 4.25rem;
        padding-bottom: 7rem;
    }
    .chat-header {
        margin: .2rem 0 1.5rem;
        padding: .4rem 0 1rem;
        border-bottom: 1px solid rgba(148, 163, 184, .18);
        animation: appear .35s ease-out both;
    }
    .chat-header h1 {
        margin: 0;
        color: #f8fafc;
        letter-spacing: -.035em;
    }
    .chat-header p {
        margin: .55rem 0 0;
        color: #aab8cf;
        font-size: .98rem;
    }
    .sidebar-brand {
        display: flex;
        align-items: center;
        gap: .75rem;
        margin: .3rem 0 .45rem;
    }
    .sidebar-brand svg { flex: 0 0 58px; }
    .sidebar-brand h2 {
        margin: 0;
        color: #f4f6ff;
        font-size: 1.12rem;
    }
    [data-testid="stChatMessage"] {
        width: 100%;
        border: 1px solid rgba(148, 163, 184, .16);
        border-left: 4px solid #14b8a6;
        border-radius: 16px;
        background: #0f172a;
        box-shadow: 0 5px 22px rgba(0, 0, 0, .13);
        animation: appear .25s ease-out both;
    }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
        border-left-color: #3b82f6;
        background: #1e293b;
    }
    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] {
        min-width: 0;
        max-width: 100%;
        overflow-x: auto;
    }
    [data-testid="stChatMessage"] table {
        width: 100%;
        min-width: 900px;
        table-layout: fixed;
        border-collapse: collapse;
    }
    [data-testid="stChatMessage"] th,
    [data-testid="stChatMessage"] td {
        min-width: 88px;
        white-space: normal;
        overflow-wrap: anywhere;
        vertical-align: top;
    }
    [data-testid="stChatInput"] {
        border: 1px solid rgba(59, 130, 246, .55);
        border-radius: 18px;
        box-shadow: 0 0 20px rgba(88, 110, 255, .13);
    }
    @keyframes appear {
        from { opacity: 0; transform: translateY(7px); }
        to { opacity: 1; transform: translateY(0); }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def conversational_response(question: str) -> str | None:
    normalized = re.sub(r"[^\w\s]", "", question.casefold())
    normalized = re.sub(r"\s+", " ", normalized).strip()
    conversational_prompts = {
        "hi",
        "hi there",
        "hello",
        "hello there",
        "hey",
        "hey there",
        "good morning",
        "good afternoon",
        "good evening",
        "how are you",
        "thanks",
        "thank you",
        "who are you",
        "what can you do",
        "what do you do",
        "what is this",
        "help",
    }
    if normalized not in conversational_prompts:
        return None

    return (
        "Hello! I’m your HR Policy Assistant. I help employees look up official "
        "HR rules on Leave Entitlements, Notice Periods, Air & Rail Travel, "
        "Holidays, and Home Office Stipends.\n\n"
        "To get started, you could ask:\n"
        "- How many annual leave days am I entitled to?\n"
        "- What is the notice period?\n"
        "- What is the home office stipend?"
    )


def answer_question(question: str) -> None:
    question = question.strip()
    if not question:
        st.warning("Please enter a question.")
        return

    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user", avatar="🧑‍💼"):
        st.markdown(question)

    answer = conversational_response(question)
    if answer is None:
        with st.chat_message("assistant", avatar="🤖"):
            with st.spinner("Searching the HR policy and preparing an answer..."):
                try:
                    response = requests.post(
                        ASK_URL,
                        json={"question": question},
                        timeout=120,
                    )
                    response.raise_for_status()
                    answer = response.json()["answer"]
                except requests.HTTPError as exc:
                    try:
                        detail = exc.response.json().get("detail", "Request failed.")
                    except (ValueError, AttributeError):
                        detail = "The backend returned an unexpected response."
                    answer = f"**Request error:** {detail}"
                except requests.RequestException:
                    answer = (
                        "**Connection error:** I couldn't reach the FastAPI backend. "
                        "Check that it is running and try again."
                    )
                except (KeyError, ValueError):
                    answer = "**Response error:** The backend returned an invalid answer."
            st.markdown(answer)
    else:
        with st.chat_message("assistant", avatar="🤖"):
            st.markdown(answer)

    st.session_state.messages.append({"role": "assistant", "content": answer})


if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    logo_svg = LOGO_PATH.read_text(encoding="utf-8")
    st.markdown(
        f'<div class="sidebar-brand">{logo_svg}<h2>HR Policy Assistant</h2></div>',
        unsafe_allow_html=True,
    )
    st.caption("Answers grounded in your official HR policy.")

    st.markdown("#### Covered Policy Topics")
    st.markdown(
        """
        <ul class="sidebar-topics">
          <li>Leave entitlements</li>
          <li>Notice periods</li>
          <li>Air &amp; rail travel</li>
          <li>Holidays</li>
          <li>Home office stipends</li>
        </ul>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("📄 Read HR Policy Document", expanded=False):
        if POLICY_FILES:
            for policy_file in POLICY_FILES:
                st.markdown(f"**{policy_file.name}**")
                try:
                    policy_data = policy_file.read_bytes()
                except OSError as exc:
                    st.error(f"Could not read {policy_file.name}: {exc}")
                    continue

                st.iframe(
                    policy_file,
                    height=500,
                    alt=f"Preview of {policy_file.name}",
                )
                st.download_button(
                    "Download PDF",
                    data=policy_data,
                    file_name=policy_file.name,
                    mime="application/pdf",
                    use_container_width=True,
                    key=f"download-{policy_file.name}",
                )
        else:
            st.info("No PDF policy document was found in the project.")

    if st.button("Clear chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    try:
        health_response = requests.get(HEALTH_URL, timeout=2)
        health_response.raise_for_status()
        st.success("Backend connected")
    except requests.RequestException:
        st.warning("Backend unavailable")
        if API_BASE_URL.startswith(("http://127.0.0.1", "http://localhost")):
            st.caption("Start FastAPI at 127.0.0.1:8000 to ask policy questions.")
        else:
            st.caption("Check that the Render API is running and API_BASE_URL is correct.")

st.markdown(
    """
    <div class="chat-header">
      <h1>HR Policy Assistant</h1>
      <p>Ask a question about your official HR policies.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

for message in st.session_state.messages:
    avatar = "🧑‍💼" if message["role"] == "user" else "🤖"
    with st.chat_message(message["role"], avatar=avatar):
        st.markdown(message["content"])

prompt = st.chat_input("Message HR Policy Assistant...")
if prompt:
    answer_question(prompt)
