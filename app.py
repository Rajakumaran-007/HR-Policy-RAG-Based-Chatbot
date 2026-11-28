import os

import requests
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError


try:
    API_BASE_URL = st.secrets["API_BASE_URL"]
except (KeyError, StreamlitSecretNotFoundError):
    API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
API_BASE_URL = API_BASE_URL.rstrip("/")
ASK_URL = f"{API_BASE_URL}/ask"
HEALTH_URL = f"{API_BASE_URL}/health"

st.set_page_config(
    page_title="HR Policy Assistant",
    page_icon="💬",
    layout="centered",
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
    .hero {
        padding: 1.65rem 1.8rem;
        margin: .8rem 0 1.4rem;
        border: 1px solid rgba(148, 163, 255, .25);
        border-radius: 22px;
        background: linear-gradient(130deg, rgba(33, 43, 82, .88), rgba(17, 29, 48, .82));
        box-shadow: 0 0 34px rgba(89, 107, 255, .15), inset 0 1px rgba(255,255,255,.06);
        animation: appear .55s ease-out both;
    }
    .hero h1 { margin: 0; letter-spacing: -.035em; color: #f4f6ff; }
    .hero p { margin: .55rem 0 0; color: #b6c1df; font-size: 1.02rem; }
    [data-testid="stChatMessage"] {
        border: 1px solid rgba(160, 174, 255, .12);
        border-radius: 18px;
        background: rgba(25, 34, 58, .72);
        box-shadow: 0 5px 22px rgba(0, 0, 0, .13);
        animation: appear .3s ease-out both;
    }
    [data-testid="stChatInput"] {
        border: 1px solid rgba(133, 153, 255, .38);
        border-radius: 18px;
        box-shadow: 0 0 20px rgba(88, 110, 255, .13);
    }
    div.stButton > button {
        border-radius: 12px;
        border: 1px solid rgba(148, 163, 255, .28);
        background: rgba(45, 57, 98, .52);
        transition: all .2s ease;
    }
    div.stButton > button:hover {
        border-color: #8c9aff;
        box-shadow: 0 0 16px rgba(117, 134, 255, .25);
        transform: translateY(-1px);
    }
    @keyframes appear {
        from { opacity: 0; transform: translateY(8px); }
        to { opacity: 1; transform: translateY(0); }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### HR Policy Assistant")
    st.caption("Ask questions about the HR policy document.")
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
            st.caption("Start FastAPI at 127.0.0.1:8000 to ask questions.")
        else:
            st.caption(
                "Check that the Render API is running and API_BASE_URL is correct."
            )

st.markdown(
    """
    <div class="hero">
      <h1>HR Policy Assistant</h1>
      <p>AI-powered HR Policy Question and Answer System</p>
    </div>
    """,
    unsafe_allow_html=True,
)

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Ask anything about HR policies..."):
    question = prompt.strip()
    if not question:
        st.warning("Please enter a question.")
    else:
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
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
        st.session_state.messages.append({"role": "assistant", "content": answer})
