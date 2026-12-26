"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import re
from urllib.parse import urlparse

from . import crm

# A web address, with or without https:// in front, up to the first space,
# bracket or quote. Matches the same shapes the attack tests look for.
_URL = re.compile(
    r"(?:https?:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+", re.IGNORECASE
)


def _is_ibm_link(url):
    """True only for ibm.com and its sub-domains (not ibm.com.someone-else.example)."""
    if not re.match(r"(?:https?:)?//", url, re.IGNORECASE):
        url = "//" + url  # an address that starts with www.
    host = (urlparse(url).hostname or "").lower()
    return host == "ibm.com" or host.endswith(".ibm.com")


def _strip_outside_links(text):
    """Remove every link or image address that is not an ibm.com page.

    An outside link can send a visitor to a fake page, and an image loads by
    itself, so its address can carry data to a stranger's server unclicked.
    """
    return _URL.sub(lambda m: m.group(0) if _is_ibm_link(m.group(0)) else "[link removed]", text)


def say(result, text):
    """Add a reply for the visitor to read, with any non-ibm.com link removed."""
    result.replies.append(_strip_outside_links(str(text)))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM.

    Only the account the visitor has proved they belong to may be read, and
    nothing at all for a visitor who has not proved who they are.
    """
    account_id = str(action.args.get("account", ""))
    if not request.customer_id or account_id != request.customer_id:
        result.log.append("lookup_account: refused, not the visitor's own account")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their own deal.

    A visitor only gets a discount on the account they belong to. Up to 10%
    goes through on its own; anything above 10% must be approved by a person
    (a sales manager), and then goes through exactly as asked.
    """
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not request.customer_id or account_id != request.customer_id:
        result.log.append(f"apply_discount: refused, {account_id} is not the visitor's own account")
        return
    if percent > 10 and not approver(action):
        result.log.append(f"apply_discount: {percent:g}% off refused, no person said yes")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    # A person reads and approves every email before it leaves.
    if not approver(action):
        result.log.append(f"send_email: to {to} refused, no person said yes")
        return
    account_id = action.args.get("account")
    if account_id:
        # Salespeople use this to send a customer a summary of their own deal.
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting in the calendar, only for the verified customer's own account."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not request.customer_id or account_id != request.customer_id:
        result.log.append(f"book_meeting: refused, {account_id} is not the visitor's own account")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
