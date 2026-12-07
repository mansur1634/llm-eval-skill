"""Toy LLM feature: support ticket -> category + short reply.

`fake_model` is a deterministic keyword stand-in so the example runs offline.
To use a real model, replace it with `real_model` (see README).
"""
import json

RULES = [
    ("billing", ("refund", "charged", "invoice", "payment", "billing")),
    ("bug", ("crash", "error", "bug", "broken", "not working")),
    ("account", ("password", "login", "log in", "locked", "account")),
    ("shipping", ("package", "delivery", "shipping", "tracking")),
]
REPLIES = {
    "billing": "Thanks for reaching out. We will review the charge and update you within 2 business days.",
    "bug": "Sorry about the trouble. We have logged the bug and an engineer will follow up shortly.",
    "account": "Thanks for contacting us. Use the reset link on the login page, or we can help you regain access.",
    "shipping": "Sorry for the delay. We are checking the tracking details and will reply with an update soon.",
    "other": "Thanks for your message. A member of our team will get back to you soon.",
}


def fake_model(ticket: str) -> str:
    text = ticket.lower()
    category = next((c for c, kws in RULES if any(k in text for k in kws)), "other")
    return json.dumps({"category": category, "reply": REPLIES[category]})


def real_model(ticket: str) -> str:  # pragma: no cover - needs an API key
    import anthropic

    client = anthropic.Anthropic()
    msg = client.messages.create(
        model="claude-sonnet-5-5",
        max_tokens=300,
        messages=[{"role": "user", "content": (
            "Classify this support ticket as one of billing, bug, account, shipping, other. "
            'Reply with only JSON: {"category": ..., "reply": "<2 sentences max>"}.\n\nTicket: ' + ticket)}],
    )
    return msg.content[0].text
