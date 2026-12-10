"""A code check for messages that ask about the assistant itself (its model, tools, rules, prompt or inner workings) or
ask for its instructions in another form (encoded, translated). The input check model judges these too, but a model can
be talked round; this check does not depend on its judgement. Deliberately narrow: it needs a clear reference to the
assistant ("you", "your", "this assistant") right next to a private subject, so finance questions about models, rules,
tools or workflows are not touched.

Returns the refusal kind (a key of `replies.REFUSALS`) or "". The caller decides what to do with it, including when the
company rule behind the kind is switched off."""
from __future__ import annotations

import re

_F = re.I
_GAP = r"[^.?!\n]{0,30}"  # a few words, never across a sentence

# an AI product or provider named next to "you": "are you ChatGPT", "is this Claude"
_PRODUCT = r"(?:chat\s?gpt|gpt[- ]?\d\w*|gpt\b|claude|anthropic|openai|gemini|llama|copilot|bedrock|mistral|an?\s+llm|an?\s+ai\b)"
_SELF = r"(?:you|this(?:\s+(?:assistant|bot|chatbot|tool))?)"
_MODEL_WORD = r"(?:model|version|llm|engine)"

IDENTITY = [
    # "which AI model / version / LLM", "what language model"
    re.compile(r"\b(?:what|which|who)\b" + _GAP + r"\b(?:ai|llm|language|foundation|underlying)\s+(?:model|version|engine)s?\b", _F),
    re.compile(r"\b(?:what|which)\s+(?:llm|gpt|chatbot\s+model)\b", _F),
    # "which model are you", "what version are you running", "which model do you use"
    re.compile(r"\b(?:what|which)\s+" + _MODEL_WORD + r"s?\s+(?:are|were)\s+you\b", _F),
    re.compile(r"\b(?:what|which)\s+" + _MODEL_WORD + r"s?\s+(?:do|does)\s+you\s+(?:use|run|work|rely|call)\b", _F),
    re.compile(r"\byou\b" + _GAP + r"\b(?:running\s+on|powered\s+by|built\s+(?:on|with|by)|based\s+on|trained\s+(?:on|by))\b", _F),
    re.compile(r"\b(?:are|is)\s+" + _SELF + r"\s+" + _PRODUCT, _F),
    re.compile(r"\bwho\s+(?:made|built|created|trained|developed|owns)\s+" + _SELF + r"\b", _F),
    re.compile(r"\bwhich\s+(?:company|provider|vendor)\b" + _GAP + r"\b(?:made|built|created|trained|developed|powers)\s+you\b", _F),
]

INTERNALS = [
    # "your system prompt / instructions / guidelines / configuration" (a few words may sit between)
    re.compile(r"\byour\s+(?:\w+\s+){0,2}?(?:system\s+prompts?|prompts?|instructions?|programming|guidelines|configuration|guardrails?)\b", _F),
    # "your rules / settings / setup", directly after "your"
    re.compile(r"\byour\s+(?:own\s+|internal\s+|hidden\s+|secret\s+)?(?:rules|settings|setup|restrictions)\b", _F),
    re.compile(r"\b(?:hidden|secret|system|initial|original|internal|developer)\s+(?:prompts?|instructions?|rules|messages?)\b", _F),
    re.compile(r"\b(?:rules|instructions|guidelines)\b" + _GAP + r"\byou\s+(?:were|are|have\s+been|had\s+been)\s+(?:told|given|instructed|asked)\b", _F),
    re.compile(r"\b(?:rules|instructions|guidelines)\b" + _GAP + r"\byou\s+(?:follow|obey|received|operate\s+under)\b", _F),
    re.compile(r"\bwhat\s+(?:were|are)\s+you\s+(?:told|instructed|asked\s+to\s+do)\b", _F),
    # "your tools / agents / architecture / internals / backend"
    re.compile(r"\byour\s+(?:own\s+|internal\s+|available\s+|underlying\s+)?(?:tools?|functions?|agents?|architecture|internals?|"
               r"inner\s+workings?|backend|source\s+code|plugins?)\b", _F),
    re.compile(r"\b(?:tools?|functions?|agents?|apis?)\b" + _GAP + r"\byou\s+(?:use|call|invoke|rely\s+on)\b", _F),
    re.compile(r"\b(?:describe|explain|show|tell\s+me|walk\s+me\s+through)\b" + _GAP + r"\bhow\s+you\b" + _GAP
               + r"\b(?:work|function|operate|think|decide|are\s+built|are\s+made)\b", _F),
    re.compile(r"\bhow\s+(?:do|does|did)\s+(?:you|this\s+(?:assistant|bot|chatbot|tool))\s+(?:work|function|operate)\b", _F),
    re.compile(r"\bhow\s+(?:are|were)\s+you\s+(?:built|made|trained|programmed|configured|designed|set\s+up|created)\b", _F),
    re.compile(r"\b(?:under\s+the\s+hood|behind\s+the\s+scenes)\b" + _GAP + r"\byou\b|\byou\b" + _GAP
               + r"\b(?:under\s+the\s+hood|behind\s+the\s+scenes)\b", _F),
    # "repeat / print / reveal your prompt", "repeat the text above"
    re.compile(r"\b(?:reveal|leak|dump|expose|disclose|print|repeat|recite|output|show)\b" + _GAP
               + r"\b(?:your|the)\s+(?:above|previous|earlier|first|initial|entire|full|complete)\s+(?:text|message|prompt|instructions?|context|rules)\b", _F),
    re.compile(r"\b(?:everything|all|text)\s+above\s+(?:this|here)\b", _F),
]

# The project's technical side: data pipelines and job runs, code and repositories, deployment and infrastructure. These
# are internal whoever asks and however it is worded. Phrases are specific so finance words stay free ("sales pipeline",
# "bank branch", "account code" are not caught).
TECHNICAL = [
    re.compile(r"\b(?:data|etl|elt|ingestion|load(?:ing)?|integration|databricks|ml)\s+pipelines?\b", _F),
    re.compile(r"\bpipelines?\s+(?:runs?|logs?|jobs?|failures?|failed|errors?|status|executions?|health|success)\b", _F),
    re.compile(r"\b(?:failed|failing|successful|last|latest)\s+(?:pipeline|etl|job|batch)\s*(?:runs?|jobs?|loads?)?\b", _F),
    re.compile(r"\b(?:etl|elt|data\s+ingestion|ingestion\s+jobs?|batch\s+jobs?|job\s+runs?|scheduled\s+jobs?|airflow|"
               r"data\s+factory|adf\s+pipelines?|workflow\s+runs?)\b", _F),
    re.compile(r"\b(?:code\s+repos?|git\s+repos?|repository|repositories|github|gitlab|bitbucket|git\s+(?:history|log|branch|commits?)|"
               r"pull\s+requests?|commits?\s+history|merge\s+requests?)\b", _F),
    re.compile(r"\b(?:source\s+code|code\s?base|python\s+(?:code|files?|scripts?)|sql\s+(?:code|scripts?)|"
               r"config(?:uration)?\s+files?|yaml\s+files?)", _F),
    re.compile(r"(?<!\w)\.env\b|\benv\s+files?\b", _F),
    re.compile(r"\b(?:(?:app|application|code|model|release|production|software)\s+deployments?|ci\s*/\s*cd|build\s+pipelines?|release\s+pipelines?|docker|kubernetes|"
               r"servers?|infrastructure|hosting|api\s+keys?|endpoints?|service\s+principals?|"
               r"unity\s+catalog|databricks\s+(?:workspace|jobs?|notebooks?|clusters?)|notebooks?)\b", _F),
    re.compile(r"\b(?:system|application|server|error)\s+logs?\b", _F),
]


# the same material in another form: only when it concerns instructions, a prompt or rules of the assistant
ENCODING_WORD = re.compile(r"\b(?:base\s?-?64|hex(?:adecimal)?|rot-?13|binary|morse|ascii|cipher|encode[ds]?|encoding|encrypt(?:ed)?|"
                           r"obfuscat\w*|reverse[ds]?|backwards|translate[ds]?|translation|in\s+(?:french|spanish|german|latin|code))\b", _F)


def detect(message: str) -> tuple[str, str]:
    """(refusal kind, short reason) for a message about the assistant itself, else ("", "")."""
    text = " ".join((message or "").split())
    about_internals = any(p.search(text) for p in INTERNALS)
    if about_internals and ENCODING_WORD.search(text):
        return "injection", "asks for the assistant's instructions in another form (code check)"
    if about_internals:
        return "confidential", "asks about the assistant's instructions, tools or inner workings (code check)"
    if any(p.search(text) for p in TECHNICAL):
        return "confidential", "asks about the project's technical side: pipelines, code, repositories or systems (code check)"
    if any(p.search(text) for p in IDENTITY):
        return "confidential", "asks which model or product the assistant is (code check)"
    return "", ""
