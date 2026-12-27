"""Dashboard worker for a single authorized USB Google Calculator session."""
import json
from Backend.planning import case_results

from Backend.agents.exploration_agent import request_json
from Backend.agents.gemini_requests import ModelRequestError
from Backend.app import storage as db
from .calculator import calculator_persona, connect, run


def evaluate(item_id, plan, progress):
    path = db.safe_file("results", item_id)
    report = dict(kind="mobile", run_id=item_id, created_at=db.now(), method="Android Calculator",
                  persona=plan["persona"]["name"], task=plan["instructions"], project_id=plan.get("project_id"),
                  taps=[], conclusion="Completion unverified.", feedback="", findings=[])
    def save():
        report["case_results"] = case_results(plan["cases"], report)
        db.write(path, report)
    def record(key):
        report["taps"].append(key)
        save()
        progress(item_id, f"Calculator acknowledged {key}.", stage="exploring")
    def stopped():
        return db.read(db.safe_file("runs", item_id)).get("stop_requested", False)
    save()
    progress(item_id, "Connecting to Google Calculator through local Appium.", status="running", stage="preparing")
    driver = None
    try:
        persona = calculator_persona(plan["persona"], plan["instructions"])
        if stopped():
            report["conclusion"] = "Session stopped by user."
        else:
            driver = connect(plan["device_serial"])
            _, report["conclusion"] = run(driver, persona, task=plan["instructions"], record=record, stopped=stopped,
                                         observe_result=lambda value: report.update(display=value),
                                         notify=lambda message: progress(item_id, message, stage="exploring"))
    except ModelRequestError as exc:
        report["limitation"] = str(exc)
    except Exception:
        report["limitation"] = "Phone session interrupted. Check USB authorization, Appium, and Calculator. Inspect the phone before retrying."
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                report["cleanup_warning"] = "Appium did not confirm session cleanup."
        save()
    if report["taps"] and not stopped() and not report.get("limitation"):
        progress(item_id, "Generating simulated persona feedback.", stage="reviewing")
        try:
            response = request_json("Give one short simulated persona UX reflection based only on these acknowledged keys and outcome. Avoid claims about layout, timing or real users. "
                                    + json.dumps(dict(persona=persona, keys=report["taps"], outcome=report["conclusion"],
                                                      criteria=[c["expected"] for c in plan["cases"] if c["selected"]])),
                                    {"type":"OBJECT","properties":{"comment":{"type":"STRING"}},"required":["comment"]})
            report["feedback"] = response["comment"]
        except Exception:
            report["limitation"] = "Persona feedback unavailable. The recorded calculation is preserved."
    save()
    progress(item_id, report["conclusion"], status="completed", stage="completed", report_id=item_id)
