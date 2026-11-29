import os
import re
from io import BytesIO
from pathlib import Path

import requests
import streamlit as st
from pypdf import PdfReader
from pypdf.errors import PdfReadError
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
        max-width: 1440px;
        padding-top: 4.25rem;
        padding-bottom: 6rem;
    }
    .hero {
        padding: 2.2rem 2rem;
        margin: .25rem 0 1.4rem;
        border: 1px solid rgba(255, 255, 255, .18);
        border-radius: 22px;
        background: linear-gradient(135deg, #1e3a8a 0%, #0d9488 100%);
        box-shadow: 0 12px 35px rgba(13, 148, 136, .18);
        animation: appear .45s ease-out both;
    }
    .hero h1 {
        margin: 0;
        color: #fff;
        letter-spacing: -.035em;
    }
    .hero p {
        margin: .55rem 0 0;
        color: rgba(255, 255, 255, .88);
        font-size: 1.02rem;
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
    .sidebar-topics {
        margin: .35rem 0 1rem;
        padding-left: 1.2rem;
        color: #cbd5e1;
        line-height: 1.8;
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
    div[data-testid="stButton"] > button {
        min-height: 2.7rem;
        border: 1px solid rgba(45, 212, 191, .32);
        border-radius: 14px;
        background: linear-gradient(135deg, rgba(30, 58, 138, .78), rgba(13, 148, 136, .62));
        color: #f8fafc;
        transition: all .2s ease;
    }
    div[data-testid="stButton"] > button:hover {
        border-color: #5eead4;
        box-shadow: 0 0 16px rgba(20, 184, 166, .22);
        transform: translateY(-1px);
    }
    @keyframes appear {
        from { opacity: 0; transform: translateY(7px); }
        to { opacity: 1; transform: translateY(0); }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def extract_policy_text(pdf_data: bytes) -> str:
    reader = PdfReader(BytesIO(pdf_data))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(page.strip() for page in pages if page.strip())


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


def queue_question(question: str) -> None:
    st.session_state["pending_question"] = question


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
                    policy_text = extract_policy_text(policy_data)
                except (OSError, PdfReadError) as exc:
                    st.error(f"Could not read {policy_file.name}: {exc}")
                    continue

                with st.container(height=350):
                    st.text(policy_text or "No readable text was found in this PDF.")
                st.download_button(
                    "Download original policy",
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
        st.session_state.pop("pending_question", None)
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
    <div class="hero">
      <h1>HR Policy Assistant</h1>
      <p>Clear, policy-grounded answers for your workplace questions.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

for message in st.session_state.messages:
    avatar = "🧑‍💼" if message["role"] == "user" else "🤖"
    with st.chat_message(message["role"], avatar=avatar):
        st.markdown(message["content"])

st.caption("Quick questions")
starter_topics = [
    ("🌴 Leave Rules", "What are my annual, casual, and sick leave entitlements?"),
    ("✈️ Air & Rail Travel", "What are the rules for air and rail travel?"),
    ("📅 Notice Period", "What is the notice period?"),
    ("💻 Home Office Stipend", "What is the home office stipend?"),
]
starter_columns = st.columns(4)
for column, (label, question) in zip(starter_columns, starter_topics):
    with column:
        st.button(
            label,
            key=f"starter-{label}",
            use_container_width=True,
            on_click=queue_question,
            args=(question,),
        )

typed_question = st.chat_input("Ask anything about HR policies...")
queued_question = st.session_state.pop("pending_question", None)
question = typed_question or queued_question
if question is not None:
    answer_question(question)
