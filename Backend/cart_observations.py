"""Read-only cart evidence for sites without a configured endpoint."""
import re


def words(text):
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def cart_section(snapshot):
    lines = [words(line) for line in snapshot.get("visible_text", "").splitlines()]
    for index, line in enumerate(lines):
        if line in {"your cart", "shopping cart", "your shopping cart", "shopping bag", "your basket"}:
            section = lines[index + 1:]
            for i, item in enumerate(section):
                if item in {"customers also bought", "you may also like", "recommended products", "checkout", "check out"}:
                    section = section[:i]
                    break
            if "remove item" in section or "subtotal" in section or "your cart is empty" in section:
                return section
    return []


def quantities(snapshot, section):
    rows = []
    for control in snapshot.get("controls", []):
        label = words(control.get("name") or "")
        name = re.fullmatch(r"quantity (?:of|for) (.+)", label)
        value = str(control.get("value", ""))
        if name and name[1] in section and control.get("type") == "number" and re.fullmatch(r"[0-9]{1,5}", value):
            rows.append((name[1], int(value)))
    return rows


def cart_result(report, history, kind, subject, matches):
    if not history:
        return
    name, expected = subject if isinstance(subject, tuple) else (subject, 1)
    term = re.sub(r"^(?:an?|the|one) ", "", words(name))
    def relevant(title):
        return bool(term and f" {term} " in f" {title} ")

    latest = history[-1]
    snapshot = report.get("final_cart_observation", latest.get("after") or
                          (latest.get("before") if latest.get("decision", {}).get("action") == "stop" else {}) or {})
    section = cart_section(snapshot)
    rows = quantities(snapshot, section)
    matching = [(title, qty) for title, qty in rows if relevant(title)]
    if kind in {"cart", "quantity"}:
        if len(matching) == 1:
            title, qty = matching[0]
            return ("Completed" if qty == expected else "Not completed",
                    f'The visible cart quantity for "{title}" was {qty}. Expected {expected}.', [latest["step"]])
        for row in matches:
            drawer = cart_section(row.get("after") or {})
            if (row.get("dispatch_state") == "acknowledged" and row.get("action_status") == "executed"
                    and not matching and len(rows) == 1 and drawer and drawer[0] == rows[0][0]
                    and not relevant(rows[0][0]) and not cart_section(row.get("before") or {})
                    and "subtotal" in section and "remove item" in section
                    and any(line in {"1 item", "1 item in your cart"} for line in section)
                    and len(matches) == 1 and not any(r.get("decision", {}).get("action") in ("fill","press","select")
                                                      for r in history if r["step"] > row["step"])):
                return "Not completed", f'The add action opened a cart showing "{rows[0][0]}". The final cart showed that item instead of the requested "{term}".', [row["step"], latest["step"]]
        if "your cart is empty" in section:
            return "Not completed", "The final cart explicitly reported that it was empty.", [latest["step"]]
    else:
        for row in matches:
            if row.get("dispatch_state") != "acknowledged" or row.get("action_status") != "executed":
                continue
            before, after = row.get("before") or {}, row.get("after") or {}
            section_after = cart_section(after)
            titles = [title for title, qty in matching if relevant(title) and title in section_after]
            before_lines = [words(line) for line in before.get("visible_text", "").splitlines()]
            if (len(titles) == 1 and titles[0] in before_lines and section_after and section_after[0] == titles[0]
                    and not cart_section(before) and expected == 1):
                return "Completed", f'An acknowledged add action opened a cart showing "{titles[0]}".', [row["step"], latest["step"]]


def capture_final_cart(report, page, observe, release):
    try:
        snapshot, handles = observe(page)
        try:
            report["final_cart_observation"] = dict(visible_text="\n".join(["Your cart", *cart_section(snapshot)]),
                controls=[{k:c.get(k) for k in ("name","type","value")} for c in snapshot.get("controls", [])
                          if c.get("type") == "number" and words(c.get("name") or "").startswith("quantity ")],
                url=snapshot.get("url"))
        finally:
            release(handles)
    except Exception:
        report["final_cart_observation"] = {}
