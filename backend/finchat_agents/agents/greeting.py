"""A message that is only a greeting, thanks or goodbye gets a fixed friendly reply: no model call, no data, no refusal."""
from __future__ import annotations

import re

from ..pack import get_pack

_FILLER = rf"(?:there|team|all|everyone|assistant|bot|{re.escape(get_pack().assistant_name.lower())}|again)"
_GREETING = re.compile(
    rf"(?:hi|hii+|hello|hey|heya|howdy|yo|greetings|good\s+(?:morning|afternoon|evening|day)|thanks|thank\s+you|thx|ty|"
    rf"many\s+thanks|thanks\s+a\s+lot|bye|goodbye|good\s*night|see\s+you|cheers)(?:\s+{_FILLER})?",
    re.I,
)
_FAREWELL = re.compile(r"bye|goodbye|good\s*night|see\s+you", re.I)
_THANKS = re.compile(r"thanks|thank|thx|ty|cheers", re.I)


def kind(message: str) -> str:
    """"greeting", "thanks", "farewell" or "" (anything else, including a greeting followed by a question)."""
    text = re.sub(r"[\s!.,:;?~*]+$", "", re.sub(r"^[\s!.,:;?~*]+", "", message or ""))
    if not text or len(text) > 40 or not _GREETING.fullmatch(text):
        return ""
    if _FAREWELL.match(text):
        return "farewell"
    return "thanks" if _THANKS.match(text) else "greeting"


def reply(which: str) -> str:
    replies = get_pack().replies
    return {"farewell": replies.farewell, "thanks": replies.thanks}.get(which, replies.greeting)
