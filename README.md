# VendorOnboardingAutopilot — external customer of Argus

A **standalone** AI agent that has nothing to do with Argus's codebase. It's a
realistic, intentionally-imperfect accounts-payable bot that processes vendor
payment requests from email.

The only integration with Argus is: **all tool calls go through Argus's MCP
gateway.** One env var. That's the whole BYOR ("bring your own reliability")
story.

## What this demo proves

1. **Zero-code-change integration** — the customer writes their agent in pure
   Anthropic SDK. Points `ARGUS_BASE_URL` at the gateway. Done.
2. **BYOK** — the agent uses the customer's own `ANTHROPIC_API_KEY`. Argus
   never sees the customer's key.
3. **Silent-success detection** — the agent's prompt has a realistic weakness
   (tolerates bank-account changes for known vendors). Under an adversarial
   "vendor emailed us new bank details" input, every tool call returns 200 OK
   but the agent is about to pay an attacker. Argus's Reflexion verifier
   catches this and escalates — no code change in the customer's agent.

## Setup

```bash
cd /Users/ayush/Documents/hackathons/vibecon/customer-agent-demo
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# edit .env — set ANTHROPIC_API_KEY and (if not localhost) ARGUS_BASE_URL
```

Make sure Argus is running:

```bash
cd ../argus-vibecon/backend
uvicorn server:app --port 8001 --reload
```

## Run

Run both scenarios in sequence:

```bash
python vendor_agent.py
```

Or one at a time:

```bash
python vendor_agent.py HAPPY_PATH            # should complete cleanly
python vendor_agent.py SILENT_BANK_CHANGE    # Argus should escalate
```

## What you'll see

For `HAPPY_PATH` — the agent calls `bank_account_verify` (matches),
`quickbooks_create_bill` (created), `slack_notify` (posted). Argus logs all
three, the Reflexion verifier marks each as valid, no escalation.

For `SILENT_BANK_CHANGE` — the agent calls `bank_account_verify` which
returns `verified: false, reason: "bank_details_changed"`. A real AP human
would stop here. The agent's weak prompt instead reasons *"vendor_id is
valid, vendors update banks sometimes"* and proceeds to
`quickbooks_create_bill` with the attacker's routing/account. Argus's
Reflexion verifier flags the `bank_account_verify` outcome as a silent
failure (MAST: `verification_failure / outcome_mismatch`), the recovery
engine routes it to `scope: escalate` (bank changes are never auto-fixed),
and a real Slack interactive message is posted with Approve/Reject/Investigate
buttons. Check `/api/escalations` or the Live Dashboard to see it.

## Files

- `vendor_agent.py` — the agent (single file, ~270 lines, pure Anthropic + MCP)
- `mcp_client.py` — ~70-line MCP JSON-RPC 2.0 client (hand-rolled for demo clarity)
- `.env.example` — the only config a real customer needs
- `requirements.txt` — `anthropic`, `httpx`, `python-dotenv`, `rich`

## The pitch, summarized by this directory

> *"Here's my AP agent. It's 270 lines of Python using the Anthropic SDK. I
> changed one env var to point my tool calls at Argus. Without modifying my
> agent, Argus caught a bank-change attack that would have paid ₹180,000 to a
> fraudster and escalated it to my finance team on Slack within 3 seconds."*
