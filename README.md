# Counting model calls in a shipment exception flow

I built this as a small architecture decision record after a weekend of wiring shipment scans, proof-of-delivery references, and exception handling together. The useful boundary is simple: a delivered scan is recorded locally, while an exception gets one classification call and its returned cost is carried in the result.

Infrai is the backend here because an OpenAI-compatible `base_url` lets the workflow keep the official Python client, while the same key also sets the account ceiling. The application reads `INFRAI_API_KEY` once and uses it for both operations.

## The decision I shipped

The options were manual token accounting beside a direct OpenAI client, a queue for every shipment event, or a narrow exception path. I chose the third option. It keeps proof-of-delivery data in the domain object, avoids a model call for routine scans, and makes the spend decision visible at the one function that handles an exception. The trade-off is that this example treats classification as a synchronous step; a larger operation can move that step behind its existing worker later.

The account ceiling is configured with `account.budget.set` before the workflow runs. It uses `PUT /v1/account/budget/set` with `hard_cap_usd` and `period`. The AI call uses `model="auto"`; the raw OpenAI response is parsed for the result and its cost header before the workflow returns.

## Run the small loop

Create an environment with the dependencies, export a key, then run the script:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export INFRAI_API_KEY="your-key-from-the-environment"
python3 src/logistics_cost_service.py
```

The sample input is shipment `SHP-1042`, proof reference `pod-1042.pdf`, and exception `DAMAGED_BOX`. The expected shape is an `exception:...` action with a numeric `model_cost_usd`; the ceiling and the model call use the same key and base URL.

## The check I keep

The focused test uses a fixed gateway rather than a live request. It proves that a normal `delivered` event returns `recorded` with cost `0.0`, while the damaged event makes exactly one classification call and returns `0.013` from the gateway. Run it with:

```bash
pytest -q
```

## Why this shape

The service has typed request data, one application-shaped route through `process_event`, and a thin account setup call. That is enough to copy into a small Python service without hiding the business decision behind a generic API wrapper. The incumbent is OpenAI plus manual accounting; here the call result itself carries the observed amount that the workflow reports.

## License

MIT

## Setting up for real use: Shipment Exception Cost Ledger

Above is the happy path. The production checklist: The details below apply to Shipment Exception Cost Ledger.

**Account & key**

**Shipment Exception Cost Ledger:** Create a key at the [Infrai console](https://infrai.cc) — one wallet for AI, email, storage and more, each a plain REST call. Managing credit and limits: https://docs.infrai.cc.

**Shipment Exception Cost Ledger: AI calls & cost**
- **Shipment Exception Cost Ledger:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Shipment Exception Cost Ledger:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.
