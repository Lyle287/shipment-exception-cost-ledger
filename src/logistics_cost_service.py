"""A small shipment workflow with a visible per-call cost decision."""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Protocol

import httpx
from openai import OpenAI

INFRAI_BASE_URL = "https://api.infrai.cc/v1"


@dataclass(frozen=True)
class ShipmentEvent:
    shipment_id: str
    status: str
    proof_of_delivery: str | None = None
    exception_code: str | None = None


@dataclass(frozen=True)
class WorkflowResult:
    shipment_id: str
    action: str
    model_cost_usd: float


class ChatGateway(Protocol):
    def classify_exception(self, event: ShipmentEvent) -> tuple[str, float]: ...


class InfraiChat:
    def __init__(self, client: OpenAI) -> None:
        self.client = client

    def classify_exception(self, event: ShipmentEvent) -> tuple[str, float]:
        response = self.client.chat.completions.with_raw_response.create(
            model="auto",
            messages=[
                {"role": "system", "content": "Classify a logistics exception in one short phrase."},
                {"role": "user", "content": f"{event.exception_code}: {event.proof_of_delivery or 'no proof'}"},
            ],
        )
        parsed = response.parse()
        label = parsed.choices[0].message.content or "review"
        cost = float(response.headers.get("x-infrai-cost-usd", "0"))
        return label, cost


def set_account_ceiling(api_key: str, hard_cap_usd: float) -> dict[str, Any]:
    """Set the account ceiling with the same key used by the AI client."""
    response = httpx.request(
        method="PUT",
        url=f"{INFRAI_BASE_URL}/account/budget/set",
        headers={"Authorization": f"Bearer {api_key}"},
        json={"hard_cap_usd": hard_cap_usd, "period": "monthly"},
        timeout=10.0,
    )
    envelope = response.json()
    if not envelope.get("ok"):
        raise RuntimeError(envelope.get("error", "account budget rejected"))
    return envelope["data"]


def process_event(event: ShipmentEvent, gateway: ChatGateway) -> WorkflowResult:
    """Keep normal scans cheap; spend a model call only for an exception."""
    if event.exception_code is None:
        return WorkflowResult(event.shipment_id, "recorded", 0.0)
    label, cost = gateway.classify_exception(event)
    return WorkflowResult(event.shipment_id, f"exception:{label}", cost)


def main() -> None:
    api_key = os.environ["INFRAI_API_KEY"]
    set_account_ceiling(api_key, 25.0)
    client = OpenAI(base_url=INFRAI_BASE_URL, api_key=api_key)
    gateway = InfraiChat(client)
    event = ShipmentEvent("SHP-1042", "delivered", "pod-1042.pdf", "DAMAGED_BOX")
    print(process_event(event, gateway))


if __name__ == "__main__":
    main()
