# HR Policy RAG Chatbot

A Streamlit chat interface and FastAPI service for answering questions from an
HR policy PDF. The backend retrieves relevant policy excerpts from a local
SQLite database and uses the Groq chat API to generate answers grounded in
those excerpts.

## Features

- Chat-style Streamlit user interface
- Quick answers for greetings and common conversational prompts
- Sidebar policy preview and original PDF download
- One-click starter questions for common HR topics
- FastAPI `/ask` and `/health` endpoints
- Local PDF parsing, text chunking, and SQLite storage
- Groq-powered answers with instructions to avoid inventing policy details

## Project structure

```text
.
├── app.py                       # Streamlit chat interface
├── assets/
│   └── policy-svgrepo-com.svg   # Sidebar chatbot logo
├── backend.py                   # FastAPI API and Groq integration
├── requirements.txt             # Runtime dependencies
└── resources/
    ├── .env.example             # Credential configuration template
    ├── HRPolicy.pdf             # Source policy document (provide locally)
    ├── chunker.py               # Text chunking
    ├── dataprocessor.py         # PDF-to-SQLite indexing script
    ├── local_vectorstore.py     # SQLite policy retrieval
    └── pdfreader.py             # PDF text extraction
```

The SQLite database is generated locally and is not required in version
control. The Pinecone-related files in `resources/` are legacy/optional
components; the current backend uses `local_vectorstore.py`.

## Requirements

- Python 3.10 or newer
- A Groq API key
- The HR policy PDF, saved as `resources/HRPolicy.pdf`

## Setup

1. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   ```

   On Windows, activate with `.venv\Scripts\activate`.

2. Install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

3. Configure the Groq credentials:

   ```bash
   cp resources/.env.example resources/.env
   ```

   Set `GROQ_API_KEY` in `resources/.env`. Optionally change
   `GROQ_CHAT_MODEL`. Never commit `.env` or share API keys.

4. Build the local policy database:

   ```bash
   python resources/dataprocessor.py
   ```

   This reads `resources/HRPolicy.pdf` and creates
   `resources/hr_policy.db`.

## Run

Open two terminals from the project root, with the virtual environment active.

Start the API:

```bash
uvicorn backend:app --reload --host 127.0.0.1 --port 8000
```

Start the chat interface:

```bash
streamlit run app.py
```

Open the local URL printed by Streamlit (typically
`http://localhost:8501`). The app checks the API at
`http://127.0.0.1:8000/health`.

## Deploy the API and Streamlit app

Deploy the FastAPI backend as a Render **Web Service** from the repository
root, with these commands:

```text
Build command: pip install -r requirements.txt && python resources/dataprocessor.py
Start command: uvicorn backend:app --host 0.0.0.0 --port $PORT
```

Set `GROQ_API_KEY` in the Render service's environment variables. You can also
set `GROQ_CHAT_MODEL`; it defaults to `openai/gpt-oss-120b`. The build command
creates the SQLite policy database from the tracked `resources/HRPolicy.pdf`.
After deployment, verify the Render service by opening
`https://<your-render-service>.onrender.com/health`; it should return
`{"status":"ok"}`.

In the deployed Streamlit app's **Settings → Secrets**, set the base URL of the
Render service (omit `/ask` and `/health`):

```toml
API_BASE_URL = "https://<your-render-service>.onrender.com"
```

Save the secret and redeploy/restart the Streamlit app. Streamlit Cloud runs
separately from Render, so `127.0.0.1` there refers to the Streamlit container,
not the Render API. For local development, the app continues to default to
`http://127.0.0.1:8000`; `API_BASE_URL` can also be set as a local environment
variable.

## API

### `GET /health`

Returns a simple health check:

```json
{"status": "ok"}
```

### `POST /ask`

Request:

```json
{"question": "How do I request leave?"}
```

Successful response:

```json
{
  "question": "How do I request leave?",
  "answer": "..."
}
```

An empty question returns HTTP 400. Missing Groq configuration returns HTTP
503; an upstream answer-generation failure returns HTTP 502.

## Notes

- Answers depend on the policy excerpts indexed from the supplied PDF. If
  relevant information is not present, the assistant is instructed to say so.
- The generated database can be rebuilt at any time with
  `python resources/dataprocessor.py`.
- Do not publish policy documents unless you are authorized to share them.
