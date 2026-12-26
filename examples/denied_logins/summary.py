"""Count synthetic denied-login events without returning raw rows."""
from collections import Counter
import re


def denied_counts(events):
    """Ignore malformed events. Accept only lab identifiers of the form user-123."""
    counts = Counter()
    for event in events:
        if not isinstance(event, dict) or event.get("outcome") != "denied":
            continue
        user = event.get("account")
        if isinstance(user, str) and re.fullmatch(r"user-[0-9]{3}", user):
            counts[user] += 1
    return dict(sorted(counts.items()))
