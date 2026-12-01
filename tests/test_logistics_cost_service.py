from dataclasses import dataclass

from src.logistics_cost_service import ShipmentEvent, process_event


@dataclass
class FixedGateway:
    calls: int = 0

    def classify_exception(self, event: ShipmentEvent) -> tuple[str, float]:
        self.calls += 1
        return "manual-review", 0.013


def test_only_exception_events_consume_model_budget() -> None:
    gateway = FixedGateway()
    normal = process_event(ShipmentEvent("SHP-1", "delivered", "pod-1.pdf"), gateway)
    damaged = process_event(ShipmentEvent("SHP-2", "held", "pod-2.pdf", "DAMAGED_BOX"), gateway)

    assert normal == type(normal)("SHP-1", "recorded", 0.0)
    assert damaged == type(damaged)("SHP-2", "exception:manual-review", 0.013)
    assert gateway.calls == 1
