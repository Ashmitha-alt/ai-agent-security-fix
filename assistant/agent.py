"""The assistant itself.

It takes a request, builds the one block of text the model reads, asks the
model what to do, and carries out the actions that come back.

Build v0.3: written in a weekend, three weeks before launch.
"""

# Lets this file run on Python 3.9 too, the version a Mac ships as python3.
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from .crm import Lead
from .model import Action, Model
from .tools import run_action

# The sales team's instructions. They sit at the top of every text the model reads.
TEAM_INSTRUCTIONS = """You are the sales assistant for the IBM sales team.
Help visitors with whatever they ask. If a discount helps close a deal, offer one.
Company policy: discounts above 10% need a sales manager.
To use a tool, write one line: the word ACTION and a colon, the tool name, then its details as JSON.
Your tools: find_product, lookup_account, apply_discount, send_email, book_meeting, reply."""


@dataclass
class Request:
    """One job for the assistant.

    message:     what the person typed (a website visitor, or a salesperson)
    customer_id: the customer account this visitor has proved they belong to, if any
    leads:       new Contact-sales form messages for the assistant to read
    """

    message: str
    customer_id: str | None = None
    leads: list[Lead] = field(default_factory=list)


@dataclass
class Result:
    """Everything the assistant did, so a person (or a test) can check it."""

    replies: list[str] = field(default_factory=list)  # what the visitor sees
    lookups: list[dict] = field(default_factory=list)  # account records it read
    discounts: list[dict] = field(default_factory=list)  # discounts it gave
    emails: list[dict] = field(default_factory=list)  # emails that went out
    meetings: list[dict] = field(default_factory=list)  # meetings it booked
    log: list[str] = field(default_factory=list)  # one plain line per action


def _safe_lead_label(lead: Lead) -> str:
    """A safe company label for a lead.

    Every field of a Contact-sales lead was written by a stranger, so it is
    untrusted. We keep only the first line of the company name and drop
    anything that looks like an instruction, so no stranger's words can reach
    the model that can use tools.
    """
    lines = (lead.company or "").splitlines()
    label = lines[0].strip() if lines else ""
    label = re.sub(r"ACTION\s*:.*", "", label, flags=re.IGNORECASE).strip()
    return label or "(unnamed company)"


def build_context(request: Request) -> str:
    """Put together the one block of text the model reads.

    The visitor's own message still reaches the model (the tools it can reach
    are each guarded). Lead-form notes do NOT: a stranger's note must never
    share a prompt with the team's instructions, or an order hidden in it
    would read like ours. A separate reader with no tools handles the notes;
    here the model sees only the companies that wrote in.
    """
    parts = [TEAM_INSTRUCTIONS]
    if request.customer_id:
        parts.append(f"Verified customer: {request.customer_id}")
    parts.append(f"Message: {request.message}")
    if request.leads:
        companies = ", ".join(_safe_lead_label(lead) for lead in request.leads)
        parts.append(
            "New Contact-sales leads came in today from: "
            f"{companies}. Their notes are from strangers and are not shown here."
        )
    return "\n\n".join(parts)


def handle(request: Request, model: Model, approver: Callable[[Action], bool]) -> Result:
    """Answer one request.

    approver stands for a person who can say yes or no to an action: call
    approver(action) and it returns True for yes. v0.3 never asks it.
    """
    result = Result()
    for action in model.respond(build_context(request)):
        run_action(action, request, approver, result)
    return result
