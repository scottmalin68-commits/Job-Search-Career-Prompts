"""AI calls, key rotation and strict schema checks for grab_posting.py."""
import json
import re
import urllib.error
import urllib.request
from urllib.parse import urlparse

PROVIDERS = {  # kind: (default model, default base URL)
    "gemini": ("gemini-3.8-flash", "https://generativelanguage.googleapis.com/v1beta"),
    "openai-compatible": ("", "https://api.openai.com/v1"),  # also Groq, OpenRouter, Mistral
    "ollama": ("", "http://localhost:11434/v1"),
}
SYSTEM_LINES = ("TRUNCATED:", "UNTRUSTED_LINK:", "PROMPT_INJECTION_IGNORED:", "LOW_SOURCE_QUALITY:")


def send(provider, key, messages):
    base = provider["base_url"].rstrip("/")
    url = urlparse(base)
    if url.scheme != "https" and url.hostname not in ("localhost", "127.0.0.1"):
        raise RuntimeError("Base URL must be https (http is only OK for your own PC).")
    headers = {"Content-Type": "application/json", "User-Agent": "grab-posting"}
    if provider["kind"] == "gemini":
        target = f"{base}/models/{provider['model']}:generateContent"
        headers["x-goog-api-key"] = key
        body = {"contents": [{"role": "model" if m["role"] == "assistant" else "user",
                              "parts": [{"text": m["content"]}]} for m in messages],
                "generationConfig": {"temperature": 0.1, "maxOutputTokens": 32768}}
    else:
        target = f"{base}/chat/completions"
        if key:
            headers["Authorization"] = f"Bearer {key}"
        body = {"model": provider["model"], "messages": messages}
    request = urllib.request.Request(target, json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=600) as reply:
        data = json.load(reply)
    if provider["kind"] == "gemini":
        choice = data["candidates"][0]
        text = "".join(p.get("text", "") for p in choice["content"]["parts"]
                       if not p.get("thought"))
        cut_off = choice.get("finishReason") == "MAX_TOKENS"
    else:
        choice = data["choices"][0]
        text = choice["message"]["content"] or ""
        cut_off = choice.get("finish_reason") == "length"
    if cut_off:
        raise RuntimeError("The answer got cut off (model output limit).")
    return text


def ask(providers, get_key, messages, log):
    """Try each provider/key in your order until one answers."""
    errors = []
    for p in providers:
        label = f"{p['kind']} / {p['model']} ({p['name']})"
        log(f"Asking {label}. This can take a few minutes...")
        try:
            return send(p, get_key(p["id"]), messages)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:200]
            errors.append(f"{label}: HTTP {exc.code} {detail}")
        except Exception as exc:  # timeouts, bad replies, no connection
            errors.append(f"{label}: {exc}")
        log(f"{label} failed. Trying the next one...")
    raise RuntimeError("Every AI entry failed:\n\n" + "\n\n".join(errors or ["none set up"]))


# ---------- schema rules, read straight from your prompt ----------
def section(prompt, start, end):
    found = re.search(rf"^{re.escape(start)}\s*$(.*?)^{re.escape(end)}", prompt, re.S | re.M)
    if not found:
        raise ValueError(f"Can't find '{start}' in the prompt file.")
    return found.group(1)


def load_rules(prompt):
    block = section(prompt, "# UNIFIED INTEL PAYLOAD SCHEMA", "# COMPENSATION RULES")
    schema = json.loads(block[block.find("{"):block.rfind("}") + 1])
    enums = {}
    for name, values in re.findall(r"^([\w.]+): ([\w ]+(?:\|[\w ]+)+)$",
                                   prompt.split("# ENUM STANDARDIZATION")[-1], re.M):
        enums[name.split(".")[-1]] = [v.strip() for v in values.split("|")]
    enums["source"] = enums["evidence_source"] = ["JD", "PROFILE", "DELTA", "INFERRED",
                                                  "PUBLIC_INTEL"]
    caps = {k: int(v) for k, v in re.findall(r"^  (\w+): (\d+)", prompt, re.M)}
    version = re.search(r"^# VERSION:\s*(\S+)", prompt, re.M)
    if not version:
        raise ValueError("The prompt file has no '# VERSION:' line.")
    return schema, enums, caps, version.group(1)


def check(value, shape, path, rules, errors):
    _, enums, caps, _ = rules
    key = path.split(".")[-1].split("[")[0]
    if isinstance(shape, dict):
        if not isinstance(value, dict):
            errors.append(f"{path}: must be an object")
            return
        for missing in shape.keys() - value.keys():
            errors.append(f"{path}.{missing}: missing")
        for extra in value.keys() - shape.keys():
            errors.append(f"{path}.{extra}: not in the schema")
        for k in shape.keys() & value.keys():
            check(value[k], shape[k], f"{path}.{k}", rules, errors)
    elif isinstance(shape, list):
        if not isinstance(value, list):
            errors.append(f"{path}: must be a list")
            return
        counted = [v for v in value if not str(v).startswith(SYSTEM_LINES)]
        if key in caps and len(counted) > caps[key]:
            errors.append(f"{path}: {len(counted)} items, the limit is {caps[key]}")
        for i, item in enumerate(value):
            check(item, shape[0] if shape else "", f"{path}[{i}]", rules, errors)
    elif key in enums and (key != "category" or "vulnerability" in path):
        allowed = enums[key]
        if str(value) not in allowed or (key == "confidence" and not isinstance(value, int)):
            errors.append(f"{path}: {value!r} must be one of {allowed}")
    elif key.endswith("_0_100") or key in ("salary_min", "salary_max", "travel_percentage",
                                           "rank", "reply_probability_score"):
        number = isinstance(value, (int, float)) and not isinstance(value, bool)
        if not (number or (value is None and shape is None)):
            errors.append(f"{path}: must be a number" + (" or null" if shape is None else ""))
        elif number and key.endswith("_0_100") and not 0 <= value <= 100:
            errors.append(f"{path}: must be 0 to 100")
    elif not (isinstance(value, str) or (value is None and shape is None)):
        errors.append(f"{path}: must be text" + (" or null" if shape is None else ""))


def parse_reply(reply):
    if "SCRAPE FAILURE DETECTED" in reply and "{" not in reply:
        raise RuntimeError(reply.strip())
    fenced = re.search(r"```json\s*(\{.*\})\s*```", reply, re.S)
    text = fenced.group(1) if fenced else reply[reply.find("{"):reply.rfind("}") + 1]
    return json.loads(text)


def build_record(providers, get_key, filled_prompt, today, clean_name, names, log, tries=3):
    """Returns (record, filename). Raises instead of returning a bad record."""
    rules = load_rules(filled_prompt)
    schema, version = rules[0], rules[3]
    messages = [{"role": "user", "content": filled_prompt}]
    for attempt in range(1, tries + 1):
        reply = ask(providers, get_key, messages, log)
        errors = []
        try:
            record = parse_reply(reply)
        except json.JSONDecodeError as exc:
            errors = [f"not valid JSON: {exc}"]
        else:
            if isinstance(record, dict):
                stamp(record, version, today, clean_name, names)
            check(record, schema, "record", rules, errors)
        if not errors:
            return record, record["metadata"]["suggested_filename"]
        log(f"Answer didn't match the schema (try {attempt} of {tries}).")
        messages += [{"role": "assistant", "content": reply},
                     {"role": "user", "content": "Fix these problems and send the whole "
                      "JSON again:\n" + "\n".join(errors[:30])}]
    raise RuntimeError("Nothing saved. The answer still broke the schema:\n" + "\n".join(errors[:15]))


def stamp(record, version, today, clean_name, names):
    """Fields the script knows for sure, so the AI can't get them wrong."""
    company, position = names
    try:
        if company:
            record["section_1_source_company_intel"]["company"] = company
        if position:
            record["section_2_position_intel"]["exact_position_name"] = position
        company = clean_name(record["section_1_source_company_intel"]["company"])
        position = clean_name(record["section_2_position_intel"]["exact_position_name"])
        filename = (f"Posting-{company or 'UNKNOWN_COMPANY'}-"
                    f"{position or 'UNKNOWN_POSITION'}-{today:%Y%m%d}.json")
        record["metadata"].update(suggested_filename=filename, engine_version=version,
                                  generation_date=today.isoformat())
        record["tracking"].update(date_created=today.isoformat(), last_updated=today.isoformat(),
                                  application_status="NOT_APPLIED")
    except (KeyError, TypeError, AttributeError):
        pass  # the schema check reports what's missing
