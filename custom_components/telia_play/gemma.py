"""Ask a Gemma model on the local network for an HBO Max code."""

from __future__ import annotations

import logging

from aiohttp import ClientError, ClientSession, ClientTimeout

from .activation import code_from_model_reply
from .const import DEFAULT_GEMMA_MODEL
from .privacy import redact

_LOGGER = logging.getLogger(__name__)

_PROMPT = (
    "Extract the HBO Max or Max one-time activation code from the message below. "
    "Reply with exactly six digits. If there is no code, reply NONE."
)


async def async_ask_gemma(
    session: ClientSession,
    base_url: str,
    text: str,
    model: str = DEFAULT_GEMMA_MODEL,
) -> str | None:
    """Send mail text to a local Ollama server and return a 6-digit code."""
    root = (base_url or "").strip().rstrip("/")
    if not root or not text.strip():
        return None
    payload = {
        "model": (model or DEFAULT_GEMMA_MODEL).strip() or DEFAULT_GEMMA_MODEL,
        "stream": False,
        "messages": [
            {"role": "user", "content": f"{_PROMPT}\n\n{text[:4000]}"},
        ],
    }
    try:
        async with session.post(
            f"{root}/api/chat",
            json=payload,
            timeout=ClientTimeout(total=45),
        ) as response:
            if response.status >= 400:
                _LOGGER.warning("Gemma request failed with status %s", response.status)
                return None
            body = await response.json(content_type=None)
    except (ClientError, TimeoutError, OSError, ValueError) as err:
        _LOGGER.warning("Gemma request failed: %s", redact(err))
        return None
    if not isinstance(body, dict):
        return None
    message = body.get("message")
    content = ""
    if isinstance(message, dict):
        content = str(message.get("content") or "")
    if not content:
        content = str(body.get("response") or "")
    return code_from_model_reply(content)
