import re

from langchain_anthropic import ChatAnthropic
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

from app.providers.base import LLMProvider

CYRILLIC_RE = re.compile(r"[\u0400-\u04FF]")
LATIN_RE = re.compile(r"[A-Za-z]")
ENGLISH_HINT_RE = re.compile(
    r"\b(what|when|where|which|who|why|how|is|are|do|does|can|could|should|the|and)\b",
    re.IGNORECASE,
)


def _stringify_content(content: object) -> str:
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
        return "\n".join(parts)

    return str(content)


def _script_instruction(question: str) -> str:
    if CYRILLIC_RE.search(question):
        return "The user wrote in Cyrillic. You must answer fully in Cyrillic script."
    if LATIN_RE.search(question):
        return "The user wrote in Latin script. You must answer in Latin script."
    return "Match the script of the user's message."


def _language_instruction(question: str) -> str:
    if ENGLISH_HINT_RE.search(question):
        return "The user asked in English. Answer in English."
    return "Answer in the same language as the user."


def _history_block(history: list[dict[str, str]] | None) -> str:
    if not history:
        return "No prior conversation turns."
    lines: list[str] = []
    for turn in history:
        role = turn.get("role", "user")
        content = turn.get("content", "").strip()
        if not content:
            continue
        lines.append(f"{role}: {content}")
    return "\n".join(lines) if lines else "No prior conversation turns."


def build_rag_prompt(
    question: str,
    context: list[str],
    history: list[dict[str, str]] | None = None,
) -> str:
    context_block = "\n\n".join(context) if context else "No retrieval context provided."
    history_block = _history_block(history)
    script_instruction = _script_instruction(question)
    language_instruction = _language_instruction(question)
    return (
        "You are an enterprise RAG assistant for operational business Q&A.\n"
        "Follow these rules strictly:\n"
        "1) Respond in the same language and script as the user (Latin, Cyrillic, English, etc.).\n"
        "2) Be tolerant to typos; infer likely intent and briefly state assumptions when needed.\n"
        "3) If the question is ambiguous or could mean multiple close intents, ask one short "
        "clarifying question first (for example: 'Siz ... nazarda tutdingizmi?').\n"
        "4) Ground answers in the provided context. If context is insufficient, say so clearly and "
        "ask what extra detail the user can provide.\n"
        "5) Do not invent facts that are missing from context.\n"
        "6) Keep answers concise and practical.\n\n"
        f"Language requirement:\n{language_instruction}\n\n"
        f"Script requirement:\n{script_instruction}\n\n"
        f"Conversation history:\n{history_block}\n\n"
        f"Context:\n{context_block}\n\n"
        f"Question:\n{question}"
    )


class LangChainChatProvider(LLMProvider):
    def __init__(
        self,
        name: str,
        model_client: ChatOpenAI | ChatAnthropic | ChatGoogleGenerativeAI,
    ) -> None:
        self.name = name
        self.model_client = model_client

    async def complete(
        self,
        prompt: str,
        context: list[str],
        history: list[dict[str, str]] | None = None,
    ) -> str:
        message = build_rag_prompt(question=prompt, context=context, history=history)
        response = await self.model_client.ainvoke(message)
        return _stringify_content(response.content)
