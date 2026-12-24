"""Session-only conversation. A pending action is consumed before any HTTP call."""

from dataclasses import dataclass

from app.qa.models import AnswerResponse
from ui.api_client import ApiError

MODES = {"hybrid": "Hybrid GraphRAG", "vector": "Vector", "keyword": "Keyword", "graph": "Graph"}
QUESTIONS = (
    "Which supervised relay is supported by 4098-9791?",
    "Which sensor has an additional 190°F set point?",
    "Which control units and protocol support 4098-9734?",
    "Which supervised relay is supported by 4098-9780?",
    "What is the general humidity range?",
    "How frequently do sensors transmit data?",
    "Compare the documented power requirements of the two supervised relay configurations.",
    "Which supervised relays are connected through compatible bases for 4098-9734?",
    "What is the price of 4098-9714?",
    "What is the difference between 2098-9739 and 2098-9737 in the datasheet?",
)


@dataclass
class Turn:
    question: str
    mode: str
    result: AnswerResponse | None = None
    error: str | None = None


def reset(state):
    state["history"] = []
    state["chat_id"] = state.get("chat_id", 0) + 1
    state.pop("pending", None)
    state.pop("notice", None)
    state["view"] = "AI Assistant"


def queue(state, question, mode):
    if not question.strip():
        state["notice"] = "Please enter a technical question."
    elif "pending" not in state:
        state["pending"] = Turn(question.strip(), mode)
        state.pop("notice", None)
        if state.get("view") != "AI Assistant":
            state["view"] = "AI Assistant"


def submit(state, client):
    turn = state.pop("pending", None)
    if turn:
        try:
            turn.result = client.ask(turn.question, turn.mode)
        except ApiError as exc:
            turn.error = str(exc)
        state["history"].append(turn)
