import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel


ROOT_DIR = Path(__file__).resolve().parent
RESOURCES_DIR = ROOT_DIR / "resources"
load_dotenv(RESOURCES_DIR / ".env")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="HR Policy Assistant API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8501",
        "http://127.0.0.1:8501",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    question: str
    answer: str


def answer_with_existing_rag(question: str) -> str:
    required_settings = ("GROQ_API_KEY",)
    missing_settings = [name for name in required_settings if not os.getenv(name)]
    if missing_settings:
        raise RuntimeError(
            "Configure the required settings in resources/.env: "
            + ", ".join(missing_settings)
        )

    from groq import Groq
    from resources.local_vectorstore import search_policy

    matching_chunks = search_policy(question, top_k=5)
    context = "\n\n".join(chunk for chunk in matching_chunks if chunk.strip())

    client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    response = client.chat.completions.create(
        model=os.getenv("GROQ_CHAT_MODEL", "openai/gpt-oss-120b"),
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an HR policy assistant. Answer using only the supplied "
                    "policy excerpts. If they do not contain the answer, say that "
                    "the available policy information does not specify it. Do not "
                    "invent policy details."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Policy excerpts:\n{context or 'No relevant excerpts were found.'}"
                    f"\n\nQuestion: {question}"
                ),
            },
        ],
    )
    answer = response.choices[0].message.content
    if not answer:
        raise RuntimeError("The language model returned an empty answer.")
    return answer.strip()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    try:
        answer = answer_with_existing_rag(question)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("HR policy answer generation failed")
        raise HTTPException(
            status_code=502,
            detail="The HR policy service could not generate an answer. Please try again.",
        ) from exc

    return AskResponse(question=question, answer=answer)
