"""Chat screen for the Text-to-SQL service.

The frontend contains no SQL or model logic: it only calls the backend API.
"""

import os

import httpx
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()  # read API_URL and API_KEY from .env
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
API_KEY = os.getenv("API_KEY", "")


def ask_api(question: str) -> dict:
    """Send the question to the backend; always return {"ok": True/False, ...}."""
    try:
        response = httpx.post(
            f"{API_URL}/api/v1/query",
            json={"question": question},
            headers={"X-API-Key": API_KEY},
            timeout=120,
        )
    except httpx.HTTPError:
        return {"ok": False, "message": "Could not reach the API. Is the backend running?"}

    try:
        body = response.json()
    except ValueError:
        return {
            "ok": False,
            "message": f"Unexpected reply from the API (status {response.status_code}).",
        }

    if response.status_code == 200:
        return {"ok": True, **body}
    error = body.get("error", {})
    return {"ok": False, "message": error.get("message", "Something went wrong.")}


def api_is_ready() -> bool:
    """Ask the backend's /ready endpoint whether it can serve questions."""
    try:
        return httpx.get(f"{API_URL}/ready", timeout=5).status_code == 200
    except httpx.HTTPError:
        return False


def show_answer(answer: dict) -> None:
    """Display either the SQL + results table, or the error message."""
    if not answer["ok"]:
        st.error(answer["message"])
        return
    st.code(answer["sql"], language="sql")
    st.dataframe(pd.DataFrame(answer["rows"], columns=answer["columns"]))
    if answer["truncated"]:
        st.warning(f"Showing the first {answer['row_count']} rows only.")


# ---------- Page layout ----------
st.set_page_config(page_title="Text-to-SQL Assistant")
st.title("Text-to-SQL Assistant")
st.caption("Ask questions about the supply-chain data in plain English.")

with st.sidebar:
    st.subheader("Backend status")
    if api_is_ready():
        st.success("API ready")
    else:
        st.error("API not ready")
    st.caption(f"API: {API_URL}")

# Remember the conversation while the page stays open.
if "history" not in st.session_state:
    st.session_state.history = []  # list of (question, answer) pairs

for past_question, past_answer in st.session_state.history:
    with st.chat_message("user"):
        st.write(past_question)
    with st.chat_message("assistant"):
        show_answer(past_answer)

question = st.chat_input("Example: Which region has the highest total sales?")
if question:
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        with st.spinner("Generating and running SQL..."):
            answer = ask_api(question)
        show_answer(answer)
    st.session_state.history.append((question, answer))
