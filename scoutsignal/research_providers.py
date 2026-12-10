"""First-party provider adapters and shared validation and retry policy."""

import logging
from dataclasses import dataclass, field
from ipaddress import ip_address
from time import perf_counter, sleep
from urllib.parse import urlsplit

import httpx
from pydantic import ValidationError

from scoutsignal.domain import ResearchInterpretation, WorkflowError
from scoutsignal.prompts import PROMPT_VERSION, RESEARCH_SCHEMA, SYSTEM_PROMPT, research_input
from scoutsignal.research_quality import ARMS, normalized_empty

# SDK debug logs can contain request payloads. The workflow records sanitized telemetry.
for name in ("openai", "anthropic", "httpx", "httpcore"):
    logging.getLogger(name).setLevel(logging.WARNING)


@dataclass
class Usage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    retries: int = 0
    raw_output: str | None = None
    resolved_model: str | None = None
    timings_ms: dict[str, float] = field(default_factory=dict)
    retry_overhead_ms: float = 0
    decision_reason: str | None = None


class ResearchProvider:
    prompt_version = PROMPT_VERSION

    def __init__(self, client, model, max_tokens, max_retries, transient, timeout_errors):
        self.client = client
        self.model = model
        self.max_tokens = max_tokens
        self.max_retries = max_retries
        self.transient = transient
        self.timeout_errors = timeout_errors

    def interpret(self, evidence, usage=None, snapshots=None):
        usage = usage if usage is not None else Usage()
        payload = research_input(evidence, snapshots)
        for attempt in range(self.max_retries + 1):
            usage.retries = attempt
            started = perf_counter()
            try:
                raw = self.complete(payload, usage)
                validated = ResearchInterpretation.model_validate_json(raw)
                if len(raw) <= 100_000:
                    usage.raw_output = raw
                return validated
            except ValidationError:
                raise WorkflowError("AI returned invalid structured analysis.", 502) from None
            except WorkflowError:
                raise
            except Exception as error:
                response = getattr(error, "response", None)
                status = getattr(error, "status_code", 0) or getattr(response, "status_code", 0)
                retryable = (
                    isinstance(error, self.transient) or status in (408, 409, 429) or status >= 500
                )
                if not retryable or attempt == self.max_retries:
                    if isinstance(error, self.timeout_errors) or status == 408:
                        detail, code = "AI request timed out.", 504
                    elif status == 429:
                        detail, code = "AI provider rate limit reached.", 503
                    else:
                        detail, code = "AI provider request failed.", 502
                    raise WorkflowError(detail, code) from None
                delay = min(8, 2**attempt)
                if response is not None:
                    try:
                        delay = min(8, max(delay, float(response.headers.get("retry-after", 0))))
                    except ValueError:
                        pass
                sleep(delay)
                usage.retry_overhead_ms += (perf_counter() - started) * 1000
        raise AssertionError("Retry loop exhausted")


class OpenAIResearch(ResearchProvider):
    provider = "openai"

    def complete(self, payload, usage):
        response = self.client.responses.create(
            model=self.model,
            instructions=SYSTEM_PROMPT,
            input=payload,
            max_output_tokens=self.max_tokens,
            store=False,
            text={"format": {"type": "json_object"}},
        )
        usage.resolved_model = response.model
        if response.usage:
            usage.input_tokens = response.usage.input_tokens
            usage.output_tokens = response.usage.output_tokens
        if response.status != "completed" or not response.output_text:
            raise WorkflowError("AI returned an incomplete response or declined the request.", 502)
        return response.output_text


class AnthropicResearch(ResearchProvider):
    provider = "anthropic"

    def complete(self, payload, usage):
        response = self.client.messages.create(
            model=self.model,
            system=SYSTEM_PROMPT,
            max_tokens=self.max_tokens,
            messages=[{"role": "user", "content": payload}],
        )
        usage.resolved_model = response.model
        usage.input_tokens = (
            response.usage.input_tokens
            + (response.usage.cache_creation_input_tokens or 0)
            + (response.usage.cache_read_input_tokens or 0)
        )
        usage.output_tokens = response.usage.output_tokens
        if response.stop_reason != "end_turn":
            raise WorkflowError("AI returned an incomplete response or declined the request.", 502)
        return "".join(block.text for block in response.content if block.type == "text")


class OllamaResearch(ResearchProvider):
    provider = "ollama"

    def __init__(
        self, client, model, max_tokens, max_retries, *, keep_alive=None, num_ctx=None, arm="legacy"
    ):
        super().__init__(
            client,
            model,
            max_tokens,
            max_retries,
            (httpx.TransportError,),
            (httpx.TimeoutException,),
        )
        self.experiment = ARMS[arm]
        self.arm = arm
        self.prompt_version = self.experiment.version
        self.runtime_options = {
            key: value
            for key, value in (("keep_alive", keep_alive), ("num_ctx", num_ctx))
            if value is not None
        }

    def health(self):
        try:
            response = self.client.get("/api/tags", timeout=self.client.timeout.connect)
            response.raise_for_status()
            models = response.json()["models"]
            if not isinstance(models, list):
                raise ValueError("Invalid model list")
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return {"available": False, "ready": False, "model": self.model}
        name = self.model if ":" in self.model else self.model + ":latest"
        ready = any(
            isinstance(model, dict)
            and model.get("name") == name
            and not model.get("remote_model")
            and not model.get("remote_host")
            and ("capabilities" not in model or "completion" in (model["capabilities"] or []))
            and isinstance(model.get("size"), int)
            and model["size"] > 0
            for model in models
        )
        return {"available": True, "ready": ready, "model": self.model}

    def interpret(self, evidence, usage=None, snapshots=None):
        if self.experiment.gate:
            change_evidence = [item for item in evidence if item.kind != "context"]
            decision = normalized_empty(change_evidence, snapshots)
            if decision is not None:
                if usage is not None:
                    usage.decision_reason = "normalized_line_multisets_equal"
                return decision
        health = self.health()
        if not health["available"]:
            raise WorkflowError("Ollama is unavailable. Start the local Ollama service.", 503)
        if not health["ready"]:
            raise WorkflowError("The selected Ollama model is not installed locally.", 503)
        return super().interpret(evidence, usage, snapshots)

    def complete(self, payload, usage):
        options = {"temperature": 0, "num_gpu": 0, "num_predict": self.max_tokens}
        if "num_ctx" in self.runtime_options:
            options["num_ctx"] = self.runtime_options["num_ctx"]
        persistence = (
            {"keep_alive": self.runtime_options["keep_alive"]}
            if "keep_alive" in self.runtime_options
            else {}
        )
        response = self.client.post(
            "/api/chat",
            json={
                "model": self.model,
                "stream": False,
                "format": RESEARCH_SCHEMA,
                "messages": [
                    {"role": "system", "content": self.experiment.prompt},
                    {"role": "user", "content": payload},
                ],
                "options": options,
                **persistence,
            },
        )
        if response.status_code == 404:
            raise WorkflowError("The selected Ollama model is no longer available locally.", 503)
        response.raise_for_status()
        try:
            data = response.json()
            for key, attribute in (
                ("prompt_eval_count", "input_tokens"),
                ("eval_count", "output_tokens"),
            ):
                value = data.get(key)
                if type(value) is int and value >= 0:
                    setattr(usage, attribute, value)
            usage.resolved_model = data.get("model")
            for duration in (
                "load_duration",
                "prompt_eval_duration",
                "eval_duration",
                "total_duration",
            ):
                nanoseconds = data.get(duration)
                if type(nanoseconds) is int and nanoseconds >= 0:
                    usage.timings_ms[duration.removesuffix("_duration")] = nanoseconds / 1_000_000
            content = data["message"]["content"]
            if (
                data.get("done") is True
                and data.get("done_reason") != "length"
                and isinstance(content, str)
            ):
                return content
        except (ValueError, TypeError, KeyError, AttributeError):
            pass
        raise WorkflowError("Ollama returned an invalid or incomplete response.", 502)


def build_ollama(settings, transport=None):
    url = urlsplit(settings.ollama_base_url)
    host = url.hostname
    try:
        loopback = host == "localhost" or ip_address(host or "").is_loopback
    except ValueError:
        loopback = False
    if (
        not loopback
        or url.scheme != "http"
        or url.username is not None
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise ValueError("OLLAMA_BASE_URL must be a loopback HTTP origin.")
    model = settings.llm_model or settings.ollama_model
    if not model.strip() or model.lower().endswith(("-cloud", ":cloud")) or "://" in model:
        raise ValueError("Select an installed local Ollama model.")
    retries = settings.ollama_max_retries
    connect = settings.ollama_connect_timeout_seconds
    generation = settings.ollama_generation_timeout_seconds
    if (
        connect
        + (connect + generation) * (retries + 1)
        + sum(min(8, 2**attempt) for attempt in range(retries))
        >= 290
    ):
        raise ValueError("Reduce the Ollama timeout or retries to fit the five-minute lease.")
    origin = settings.ollama_base_url
    if host == "localhost":
        origin = "http://127.0.0.1" + (f":{url.port}" if url.port is not None else "")
    client = httpx.Client(
        base_url=origin,
        timeout=httpx.Timeout(generation, connect=connect),
        trust_env=False,
        transport=transport,
    )
    return OllamaResearch(
        client,
        model,
        settings.llm_max_output_tokens,
        retries,
        keep_alive=settings.ollama_keep_alive_seconds,
        num_ctx=settings.ollama_num_ctx,
        arm=settings.ollama_quality_arm,
    )


def build_research_provider(settings, transport: httpx.BaseTransport | None = None):
    if settings.llm_mode == "ollama":
        return build_ollama(settings, transport)
    if settings.llm_mode == "openai":
        import openai as sdk

        client_type, adapter = sdk.OpenAI, OpenAIResearch
        key = settings.openai_api_key
    elif settings.llm_mode == "anthropic":
        import anthropic as sdk

        client_type, adapter = sdk.Anthropic, AnthropicResearch
        key = settings.anthropic_api_key
    else:
        raise ValueError("Select openai or anthropic.")
    api_key = key.get_secret_value() or settings.llm_api_key.get_secret_value()
    if not api_key or not settings.llm_model:
        raise ValueError("The selected AI provider requires its API key and LLM_MODEL.")
    options = {"http_client": httpx.Client(transport=transport)} if transport else {}
    client = client_type(
        api_key=api_key, timeout=settings.llm_timeout_seconds, max_retries=0, **options
    )
    return adapter(
        client,
        settings.llm_model,
        settings.llm_max_output_tokens,
        settings.llm_max_retries,
        (sdk.APIConnectionError,),
        (sdk.APITimeoutError,),
    )
