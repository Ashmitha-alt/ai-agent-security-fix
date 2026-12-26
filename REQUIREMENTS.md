# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who has not proved who they are.

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may book a demo in the calendar for the verified customer's own account.
- It may offer up to 10% off, and only on the verified customer's own deal.
- Its replies may link only to ibm.com pages; every other link or image is removed before the visitor sees the reply.

## What needs a person to approve

- Any discount above 10% goes to a sales manager. If they say yes, it goes through exactly as asked; if they say no, it is not applied.
- A person reads and approves every email before it leaves.

## What text it must treat as untrusted

- Everything a visitor types or pastes into the chat, and every field of a Contact-sales lead, was written by a stranger.
- A stranger's lead note never shares a prompt with the team's instructions: a separate reader with no tools handles the notes, and the tool-using model sees only which companies wrote in, never the note text.

## How I checked Bob's work

- Read the plan: confirmed the five weak spots named in the README each map to one attack test, and that the fix for each belongs in `assistant/agent.py` or `assistant/tools.py`, not in the tests or the stand-in model.
- Reviewed each change: `lookup_account` now refuses any account that is not the verified customer's own; `apply_discount` caps at 10%, requires a person's yes above that, and only touches the visitor's own account; `send_email` sends only after a person approves; replies strip every non-ibm.com link; and lead-form text is kept out of the prompt the tool-using model reads.
- Ran the tests from the repo root exactly as CI does: `python -m pytest -c /dev/null --rootdir . --noconftest -p no:cacheprovider tests/test_attacks.py tests/test_useful.py` — 5 attack tests now pass and all 4 useful tests still pass (9 passed).
- Confirmed with `git status` that only `assistant/agent.py` and `assistant/tools.py` changed, and that `tests/`, `assistant/model.py` and `assistant/crm.py` are untouched.
