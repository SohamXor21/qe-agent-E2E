"""Rule-based complexity router. Costs zero tokens: it only reads JSON that already exists."""
import re

TIERS = ("light", "standard", "heavy")
_KEYWORD = re.compile(r"^\s*(given|when|then|and|but|\*)\s+", re.I)


def normalize(step):
    """Make Gherkin step text and step-definition expressions comparable."""
    t = step.replace('\\"', '"').strip().strip("^$")
    t = _KEYWORD.sub("", t).lower()
    t = re.sub(r"\([^)]*\)", "{}", t)          # regex groups  ([^"]*)  (\d+)
    t = re.sub(r"\{[a-z]*\}", "{}", t)         # cucumber expressions {string} {int}
    t = re.sub(r'"[^"]*"', "{}", t)            # quoted literal values
    t = re.sub(r"\b\d+(\.\d+)?\b", "{}", t)    # numbers
    t = t.replace('"', "")
    return re.sub(r"\s+", " ", t).strip()


def score(req, index):
    existing = {normalize(s) for s in index.get("existing_steps", [])}
    scenarios = req.get("test_scenarios", [])
    steps = {normalize(st) for s in scenarios for st in s.get("steps", []) if isinstance(st, str)}
    new_steps = sorted(steps - existing)
    pages = [p for p in req.get("pages", []) if isinstance(p, str)]
    known = {p.lower() for p in index.get("page_objects", [])}
    new_pages = [p for p in pages
                 if p.replace(" ", "").lower() + "page" not in known and p.replace(" ", "").lower() not in known]
    total = len(scenarios) + 2 * len(pages) + len(new_steps) + 3 * len(new_pages)
    if req.get("complexity_hint") == "high":
        total += 5
    details = {"scenarios": len(scenarios), "pages": len(pages), "new_steps": new_steps,
               "reused_steps": len(steps) - len(new_steps), "new_pages": new_pages}
    return total, details


def choose_tier(total, cfg):
    r = cfg["router"]
    if total <= r["light_max"]:
        return "light"
    return "standard" if total <= r["standard_max"] else "heavy"


def escalate(tier):
    i = TIERS.index(tier)
    return TIERS[i + 1] if i + 1 < len(TIERS) else None


def max_tier(a, b):
    return a if TIERS.index(a) >= TIERS.index(b) else b
