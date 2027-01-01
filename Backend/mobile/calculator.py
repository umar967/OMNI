"""USB Calculator proof of concept. Appium is optional for the web application."""
import argparse
from Backend.persona_engine.resolver import public_context
import json
import re
import operator
from pathlib import Path

from Backend.agents.exploration_agent import request_json
from Backend.agents.reasoning import Purpose
from Backend.persona_engine.resolver import agent_persona, resolve_persona

PACKAGE = "com.google.android.calculator"
KEYS = {"digit_7": "7", "op_mul": "×", "digit_8": "8", "eq": "="}
SEQUENCE = list(KEYS.values())


OPERATIONS = {"+": operator.add, "−": operator.sub, "×": operator.mul, "÷": operator.floordiv}
BUTTONS = {**{f"digit_{n}":str(n) for n in range(10)}, "op_add":"+", "op_sub":"−",
           "op_mul":"×", "op_div":"÷", "eq":"="}


def arithmetic(task):
    text = task.strip().lower().rstrip(".?!").strip()
    for verb, connector, symbol in [("multiply","by","×"), ("divide","by","÷"), ("add","and","+")]:
        match = re.fullmatch(fr"{verb} (\d{{1,3}}) {connector} (\d{{1,3}})", text)
        if match:
            text = symbol.join(match.groups())
    match = re.fullmatch(r"(?:calculate |compute |what is )?([0-9]{1,3})\s*([+×x*÷/−-])\s*([0-9]{1,3})", text)
    if not match:
        raise ValueError("Enter one calculation, for example 12 × 6, Add 4 and 7, or 18 / 3.")
    left, op, right = match.groups()
    op = {"*":"×","x":"×","-":"−","/":"÷"}.get(op, op)
    a, b = int(left), int(right)
    if op == "÷" and (not b or a % b):
        raise ValueError("Choose a division with a whole-number result.")
    return [*str(a), op, *str(b), "="], str(OPERATIONS[op](a,b))


def element(driver, resource):
    matches = driver.find_elements("id", f"{PACKAGE}:id/{resource}")
    if len(matches) == 1 and matches[0].is_displayed():
        return matches[0]


def check_app(driver):
    if driver.current_package != PACKAGE:
        raise RuntimeError("Calculator lost focus. Demo stopped.")


def decide(persona, visible, taps):
    schema = {"type": "object", "properties": {"key": {"type": "string", "enum": [*visible, "stop"]}},
              "required": ["key"]}
    return request_json("Use this persona to perform the task on Android Calculator and press equals. "
                        "Enter the left operand, operator, then right operand, one key per turn. Use acknowledged_keys to resume at the next digit. Press equals only after the full expression is entered. Choose one available key or stop. "
                        + json.dumps(dict(persona=public_context(persona), visible_keys=list(visible), acknowledged_keys=taps)), schema, purpose=Purpose.MOBILE_DECISION)["key"]


def run(driver, persona, choose=decide, *, task="7 × 8", record=lambda key: None, stopped=lambda: False, notify=lambda message: None, observe_result=lambda value: None):
    sequence, expected = arithmetic(task)
    buttons = {resource:key for resource,key in BUTTONS.items() if key in sequence}
    taps = []
    check_app(driver)
    formula = element(driver, "formula")
    if formula is None or formula.text.strip():
        return taps, "Start with a visible empty formula."
    rejected = 0
    for _ in range(12):
        check_app(driver)
        if stopped():
            return taps, "Session stopped by user."
        visible = {}
        for resource, key in buttons.items():
            if key == "=" and taps != sequence[:-1]:
                continue
            control = element(driver, resource)
            if control is not None and control.is_enabled():
                visible[key] = control
        if not visible:
            break
        key = choose(persona, visible, taps.copy())
        if stopped():
            return taps, "Session stopped by user."
        if key == "stop":
            break
        if key not in visible:
            rejected += 1
            notify("Unavailable key withheld before dispatch. Rechecking Calculator.")
            if rejected >= 2:
                return taps, "Completion unverified. Two unavailable key selections were withheld."
            continue
        check_app(driver)
        target = element(driver, next(resource for resource, label in buttons.items() if label == key))
        if target is None or target.id != visible[key].id or not target.is_enabled():
            break
        target.click()
        taps.append(key)
        record(key)
        if key == "=":
            check_app(driver)
            result = element(driver, "result_final")
            if result is not None:
                displayed = result.text.strip().replace("−", "-").replace(",", "")
                observe_result(displayed[:32])
                if taps != sequence or displayed != expected:
                    return taps, f"Calculation did not match the task. Display: {result.text[:32]}"
                return taps, f"Task completed: observed final result {expected}."
            break
    return taps, "Completion unverified."


def calculator_persona(data, task="Calculate 7 × 8 and press equals."):
    """Use the physical handset's native viewport for this demo."""
    runtime = resolve_persona(data, task=task)
    environment = runtime.persona.profile.environment
    if environment.device != "mobile" or environment.input_method != "touch":
        raise ValueError("This demo requires a mobile touch persona.")
    native = {"profile.environment.device", "profile.environment.input_method",
              "profile.environment.viewport"}
    for issue in runtime.unsupported_capabilities:
        if issue.path not in native:
            raise ValueError(f"{issue.path}: {issue.message}")
    persona = agent_persona(runtime)
    persona["task"] = runtime.task
    return persona


def connect(serial):
    from appium import webdriver
    from appium.options.android import UiAutomator2Options
    options = UiAutomator2Options().load_capabilities({
        "platformName": "Android", "appium:automationName": "UiAutomator2", "appium:udid": serial,
        "appium:appPackage": PACKAGE, "appium:appActivity": "com.android.calculator2.Calculator",
        "appium:noReset": True, "appium:newCommandTimeout": 180})
    return webdriver.Remote("http://127.0.0.1:4723", options=options)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", required=True, help="Authorized USB serial from adb devices")
    parser.add_argument("--run", action="store_true", help="Allow Gemini decisions and calculator taps")
    args = parser.parse_args()
    driver = connect(args.serial)
    try:
        check_app(driver)
        if args.run:
            preset = Path(__file__).resolve().parents[1] / "personas/mobile_user.json"
            persona = calculator_persona(json.loads(preset.read_text(encoding="utf-8")))
            print(run(driver, persona))
        else:
            print("Visible demo keys:", [key for resource, key in KEYS.items() if element(driver, resource)])
            print("Formula field visible:", element(driver, "formula") is not None)
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
