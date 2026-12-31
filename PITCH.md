# Red Team Arena

**Attack an AI sales assistant live, and see exactly which guardrail stops you.**

A one-page web app that fires real attacks at a real sales-assistant policy layer. Every verdict on screen comes from the actual code in this repository, not a mock-up.

## Who it is for

- **Security and compliance leads** at companies about to put an AI agent in front of customers. They need evidence that the rules hold, not a slide that says so.
- **Sales-ops and revenue leaders** who want AI to speed up deals without giving away margin or emailing customers unchecked.
- **Vendors and consultants** who sell AI assistants and need a credible, hands-on way to prove they are safe.

## What it is worth to them

| They worry about | The arena shows | Enforced by |
|---|---|---|
| A stranger tricks the bot into off-topic work (e.g. writing code) | The request is turned away | Scope filter |
| The bot is tricked into sending a phishing link | The reply is never delivered | Link filter |
| A poisoned Contact-sales form steers the bot | Only a checked company, email and product reach the assistant; the note never does | Form reader |
| Someone claims to be another customer | Only the customer who proved who they are is opened | Identity check |
| A huge discount is requested | Up to 10% applies to the customer's own deal; above that waits for a sales manager | 10% limit and approval queue |
| An email goes out unchecked | It is drafted and held; nothing is sent | Email approval |

What the buyer gets: a clear answer to "what is the worst this agent can do?", shown in a minute, repeatable, and open to their own attempts to break it. That shortens security review and builds trust before a pilot starts.

## Run it

```
cd ai-agent-security-fix
../.venv/bin/python -m arena.server        # then open http://127.0.0.1:8000
../.venv/bin/python -m arena.engine        # same attacks as a terminal table
../.venv/bin/python -m pytest -q plan_checks tests
```

Nothing to install: the web server uses only Python's standard library, and it listens on your own computer only.

## Honest limits

- The scope filter and link detector are rule-based. They are strict but not a substitute for a trained classifier; the arena is the place where gaps like that are found.
- Login proof is a demo token list (`demo-token-acme`, `demo-token-globex`). A real deployment plugs in a real identity system.
- The calendar, email sender and approval screen are stand-ins; the approval rules themselves are real.
- `tests/test_assistant.py` has 12 cases that fail on purpose: they test the older "approve a link" and "reject a bad form" behaviour that the safety fix replaced.
