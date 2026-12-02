"""Shared API accounting; never assume an unknown model is free."""
from dataclasses import asdict, dataclass
import json
import os

from .config import CLAUDE_MODEL, PRICES, PRICE_CHECKED, PRICE_SOURCE


def model_name():
    model = os.getenv("CLAUDE_MODEL", CLAUDE_MODEL)
    if model not in PRICES:
        raise ValueError("No configured pricing for model: " + model)
    return model


@dataclass(frozen=True)
class Usage:
    model: str
    input_tokens: int
    output_tokens: int

    def as_dict(self):
        rates = PRICES[self.model]
        return {**asdict(self), "cost_usd": (self.input_tokens * rates["input"] +
                self.output_tokens * rates["output"]) / 1_000_000,
                "price_checked": PRICE_CHECKED, "price_source": PRICE_SOURCE}


def request_json(system, payload, client=None, *, max_tokens=1024, schema=None, usage_log=None):
    model = model_name()
    if client is None:
        from anthropic import Anthropic
        client = Anthropic(max_retries=0)
    options = {}
    if schema is not None:
        options["output_config"] = {"format": {"type": "json_schema", "schema": schema}}
    response = client.messages.create(
        model=model, max_tokens=max_tokens, system=system,
        messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
        **options)
    usage = getattr(response, "usage", None)
    if usage_log is not None:
        usage_log.append(Usage(model, usage.input_tokens, usage.output_tokens).as_dict()
                         if usage is not None else None)
    return json.loads("".join(block.text for block in response.content if block.type == "text"))
