"""Provider-free scenario planning for authorized fixtures.
Plans are proposals, not execution results or proof of realism.
"""
from copy import deepcopy
LIBRARY_VERSION = "1.0"
SAFETY = "No account submission, payment, external message, or destructive action."
TEMPLATES = {
    "choose": {"id": "shop.choose.v1", "slots": ("category", "need"), "capabilities": ("catalog",), "coverage": ("discovery",), "effort": 2, "pattern": "Find a {category} suitable for {need}."},
    "compare": {"id": "shop.compare.v1", "slots": ("category", "scope", "tie_rule"), "capabilities": ("catalog",), "coverage": ("comparison",), "effort": 3, "pattern": "Find the least expensive eligible {category} within {scope}. If prices tie, {tie_rule}."},
    "cart": {"id": "shop.cart.v1", "slots": ("product", "quantity", "quantity_mode"), "capabilities": ("cart",), "coverage": ("cart",), "effort": 2},
    "lookup": {"id": "info.lookup.v1", "slots": ("topic",), "capabilities": ("information",), "coverage": ("lookup",), "effort": 1, "pattern": "Find information about {topic}."},
}
ALIASES = {"choose a product": "choose", "find a product": "choose", "compare prices": "compare", "least expensive": "compare", "manage a cart": "cart", "add to basket": "cart", "find information": "lookup", "look up information": "lookup"}
def family(value):
    value = " ".join(str(value).lower().split())
    return value if value in TEMPLATES else ALIASES.get(value)
def problems(key, slots, fixture, persona):
    t = TEMPLATES[key]
    issues = ["missing slot: " + s for s in t["slots"] if slots.get(s) in (None, "")]
    if fixture.get("authorized") is not True or not fixture.get("revision"):
        issues.append("authorized fixture and revision required")
    for cap in t["capabilities"]:
        state = fixture.get("capabilities", {}).get(cap, "unknown")
        if state != "present":
            issues.append("capability " + cap + ": " + str(state))
    for name, supported in (("device", "devices"), ("input_method", "input_methods")):
        if not persona.get(name) or persona[name] not in fixture.get(supported, []):
            issues.append(name + " unsupported or unknown")
    if key == "choose" and fixture.get("suitability_known") is not True:
        issues.append("suitability facts unknown")
    if key == "cart":
        if type(slots.get("quantity")) is not int or slots["quantity"] < 1:
            issues.append("positive integer quantity required")
        if slots.get("quantity_mode") not in ("total", "additional"):
            issues.append("clarify total versus additional quantity")
        if fixture.get("initial_cart_observed") is not True:
            issues.append("initial cart unknown")
    if key == "compare":
        items = fixture.get("comparables", [])
        valid = isinstance(items, list) and len(items) >= 2 and fixture.get("comparison_scope") == slots.get("scope") and all(isinstance(x, dict) and x.get("eligible") is True and x.get("category") == slots.get("category") and type(x.get("price")) in (int, float) and 0 <= x["price"] < float("inf") and x.get("currency") and x.get("unit") for x in items)
        if not valid or len({(x["currency"], x["unit"]) for x in items}) != 1 or fixture.get("catalog_complete") is not True:
            issues.append("comparison coverage or comparable prices unknown")
    return issues
def build_case(key, slots, fixture, persona, action_budget, original=None):
    t = TEMPLATES[key]
    issues = problems(key, slots, fixture, persona)
    if type(action_budget) is not int or action_budget < 1:
        issues.append("positive action budget required")
    missing = any(slots.get(s) in (None, "") for s in t["slots"])
    task = original if original is not None else ""
    if original is None and not missing:
        if key == "cart" and slots["quantity_mode"] in ("total", "additional"):
            verb = "Have a total of" if slots["quantity_mode"] == "total" else "Add"
            task = f"{verb} {slots['quantity']} {slots['product']} in your basket."
        elif key != "cart":
            task = t["pattern"].format(**slots)
    return {
        "contract_version": LIBRARY_VERSION, "template_id": t["id"], "family": key,
        "required_slots": list(t["slots"]), "bindings": deepcopy(slots),
        "preconditions": list(t["capabilities"]), "limitations": issues,
        "persona_eligibility": {"device": persona.get("device"), "input_method": persona.get("input_method")},
        "task_text": task, "action_budget": action_budget, "safety_boundary": SAFETY,
        "private_success_conditions": ["Human review required; no automatic pass."],
        "evidence_needs": ["Initial and final observations appropriate to the goal"],
        "unsupported_state_handling": "human_review", "fixture_revision": fixture.get("revision"),
        "coverage": list(t["coverage"]), "effort": t["effort"],
        "status": "needs_clarification" if issues else "proposed",
    }
def generate_plan(brief, fixture, persona, scenario_budget, action_budget):
    """Generate proposals from explicit structured choices, not arbitrary NLP."""
    if not all(isinstance(x, dict) for x in (brief, fixture, persona)):
        raise TypeError("brief, fixture and persona must be mappings")
    if brief.get("mode") not in ("specific", "broad") or not isinstance(brief.get("text"), str) or not brief["text"].strip():
        raise ValueError("specific or broad mode and original text required")
    if type(scenario_budget) is not int or scenario_budget < 1:
        raise ValueError("positive scenario budget required")
    slots = deepcopy(brief.get("slots", {}))
    if not isinstance(slots, dict) or not isinstance(brief.get("families", []), list):
        raise ValueError("slots and families must be structured")
    raw = brief.get("families", [])
    unresolved = deepcopy(brief.get("unparsed", ["unparsed spans not supplied"]))
    if not isinstance(unresolved, list):
        raise ValueError("unparsed must be a list")
    plan = {"version": LIBRARY_VERSION, "inputs": deepcopy(brief), "fixture_revision": fixture.get("revision"), "scenario_budget": scenario_budget, "action_budget": action_budget, "selected": [], "excluded": [], "gaps": [], "unparsed": unresolved}
    keys = [family(x) for x in raw]
    for value, key in zip(raw, keys):
        if key is None:
            plan["unparsed"].append(value)
    if brief["mode"] == "specific":
        if len(keys) != 1 or keys[0] is None:
            plan["selected"].append({"contract_version": LIBRARY_VERSION, "task_text": brief["text"], "status": "needs_clarification", "limitations": ["Specify one supported family"], "safety_boundary": SAFETY, "unsupported_state_handling": "human_review"})
        else:
            case = build_case(keys[0], slots, fixture, persona, action_budget, brief["text"])
            case["limitations"].append("Review the exact goal and safety boundary before use")
            case["status"] = "needs_clarification"
            case["selection_reasons"] = ["Explicit goal retained unchanged"]
            plan["selected"].append(case)
        plan["status"] = "needs_clarification"
        return plan
        plan["unparsed"].extend("Unrequested family slots: " + x for x in sorted(str(k) for k in slots if k not in keys))
    if not keys:
        plan["unparsed"].append("Select at least one family")
    for key in sorted(set(k for k in keys if k)):
        data = slots.get(key)
        if not isinstance(data, dict):
            plan["unparsed"].append("Provide slots for " + key)
        else:
            plan["unparsed"].extend(key + ": " + str(x) for x in sorted(set(data) - set(TEMPLATES[key]["slots"])))
    if plan["unparsed"]:
        plan["status"] = "needs_clarification"
        return plan
    pool = []
    for key in sorted(set(keys)):
        case = build_case(key, slots[key], fixture, persona, action_budget)
        if case["status"] == "proposed":
            pool.append(case)
        else:
            plan["excluded"].append(case)
    targets = brief.get("objectives")
    if targets is None:
        targets = [item for key in keys for item in TEMPLATES[key]["coverage"]]
    if not isinstance(targets, list) or not all(isinstance(x, str) for x in targets):
        raise ValueError("objectives must be a list of coverage labels")
    uncovered = set(targets)
    while pool and uncovered and len(plan["selected"]) < scenario_budget:
        def rank(case):
            gain = len(set(case["coverage"]) & uncovered)
            preference = case["family"] in persona.get("declared_goals", []) or (persona.get("website_familiarity") == "first_visit" and case["family"] == "choose")
            return (-gain, -int(preference), case["effort"], case["template_id"])
        pool.sort(key=rank)
        case = pool.pop(0)
        gain = set(case["coverage"]) & uncovered
        if not gain:
            pool.insert(0, case)
            break
        case["selection_reasons"] = ["Covers: " + ", ".join(sorted(gain))]
        plan["selected"].append(case)
        uncovered -= gain
    for case in pool:
        case["selection_reasons"] = ["Budget reached or no uncovered objective"]
        plan["excluded"].append(case)
    plan["gaps"] = sorted(uncovered)
    plan["status"] = "incomplete" if plan["gaps"] else "proposed"
    return plan
def persona_payload(case, persona):
    """Project only a proposed goal and explicit ordinary traits."""
    if case.get("status") != "proposed" or not case.get("task_text"):
        raise ValueError("Case requires clarification or review before use")
    allowed = ("name", "technical_skill", "website_familiarity", "domain_familiarity")
    traits = {key: persona[key] for key in allowed if isinstance(persona.get(key), str)}
    return {"task": case["task_text"], "persona": traits}