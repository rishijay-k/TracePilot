"""Explicit localhost-only Ollama investigation client."""

import json
import os
import re

from urllib.error import URLError
from urllib.request import (
    Request,
    ProxyHandler,
    build_opener,
)


OLLAMA_ENDPOINT = "http://127.0.0.1:11434/api/chat"


def review_with_ollama(evidence, schema_type, instructions):
    model = os.getenv(
        "OLLAMA_MODEL",
        "gemma3:4b",
    ).strip()

    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._:-]{0,79}",
        model,
    ):
        raise ValueError("Invalid local model name")

    payload = {
        "model": model,
        "stream": False,
        "format": schema_type.model_json_schema(),
        "options": {"temperature": 0},
        "messages": [
            {
                "role": "system",
                "content": instructions,
            },
            {
                "role": "user",
                "content": json.dumps(evidence),
            },
        ],
    }

    request = Request(
        OLLAMA_ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json"
        },
        method="POST",
    )

    # Ignore external HTTP proxy settings.
    # This request must remain on localhost.
    opener = build_opener(ProxyHandler({}))

    try:
        with opener.open(
            request,
            timeout=120,
        ) as response:
            raw = response.read(131073)

    except (URLError, TimeoutError, OSError):
        raise RuntimeError(
            "Local Ollama request failed. "
            "Check Ollama service and installed model."
        ) from None

    if len(raw) > 131072:
        raise ValueError(
            "Ollama response exceeds size limit"
        )

    try:
        result = json.loads(raw)
        content = result["message"]["content"]

        if not isinstance(content, str):
            raise ValueError("Missing model content")

        return schema_type.model_validate_json(content)

    except (ValueError, TypeError, KeyError):
        raise ValueError(
            "Ollama returned invalid investigation data"
        ) from None
