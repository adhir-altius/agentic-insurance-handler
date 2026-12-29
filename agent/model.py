"""The agent's model, and how its calls are retried."""

import os

import httpx
from dotenv import load_dotenv
from langchain.agents.middleware import ModelRetryMiddleware, ToolRetryMiddleware
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash"
MODEL_TIMEOUT = 120
RETRIES = 3
RETRY_DELAY = 2.0


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or DeepSeek V4.1 Flash by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
        timeout=MODEL_TIMEOUT,
        max_retries=0,  # the retry middleware does this
    )


def retry_model() -> ModelRetryMiddleware:
    """Retry a failed model call, waiting longer each time, then raise the error."""
    return ModelRetryMiddleware(
        max_retries=RETRIES, initial_delay=RETRY_DELAY, on_failure="error"
    )


def retry_tools(tools: list[BaseTool]) -> ToolRetryMiddleware:
    """Retry a tool that can't reach the backend, then raise the error."""
    return ToolRetryMiddleware(
        max_retries=RETRIES,
        tools=[*tools],
        retry_on=(httpx.HTTPError,),
        initial_delay=RETRY_DELAY,
        on_failure="error",
    )
