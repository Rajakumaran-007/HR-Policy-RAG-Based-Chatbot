import sqlite3
from pathlib import Path

from pdfreader import read_pdf
from chunker import chunk_pages


RESOURCES_DIR = Path(__file__).resolve().parent
DATABASE_PATH = RESOURCES_DIR / "hr_policy.db"
PDF_PATH = RESOURCES_DIR / "HRPolicy.pdf"


def run() -> int:
    pages = read_pdf(str(PDF_PATH))
    chunks = chunk_pages(pages, chunk_size=900, chunk_overlap=150)

    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS policy_chunks "
            "(id INTEGER PRIMARY KEY, chunk_index INTEGER UNIQUE, text TEXT NOT NULL)"
        )
        connection.execute("DELETE FROM policy_chunks")
        connection.executemany(
            "INSERT INTO policy_chunks (chunk_index, text) VALUES (?, ?)",
            [(index, chunk) for index, chunk in enumerate(chunks)],
        )

    print(f"Stored {len(chunks)} policy chunks in {DATABASE_PATH}")
    return len(chunks)


if __name__ == "__main__":
    run()