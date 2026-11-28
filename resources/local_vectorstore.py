import sqlite3
import re
from pathlib import Path
from typing import List


DATABASE_PATH = Path(__file__).resolve().parent / "hr_policy.db"


def search_policy(query: str, top_k: int = 5) -> List[str]:
    if not DATABASE_PATH.exists():
        raise RuntimeError(
            "The local HR policy database does not exist. Run "
            "'python resources/dataprocessor.py' first."
        )

    terms = [
        term.lower()
        for term in re.findall(r"[a-z0-9]+", query)
        if len(term) > 2
    ]

    with sqlite3.connect(DATABASE_PATH) as connection:
        rows = connection.execute(
            "SELECT text FROM policy_chunks ORDER BY chunk_index"
        ).fetchall()

    if not terms:
        return [text for (text,) in rows[:top_k]]

    ranked = []
    for (text,) in rows:
        lowered = text.lower()
        score = sum(lowered.count(term) for term in set(terms))
        if score:
            ranked.append((score, text))

    ranked.sort(key=lambda item: item[0], reverse=True)
    return [text for _, text in ranked[:top_k]]
