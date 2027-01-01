"""Retry only the report review for a saved exploration run."""

import argparse
import json
from pathlib import Path

from Backend.agents.exploration_agent import apply_review, clean_review, review_run
from Backend.agents.reasoning import ModelRequestError, provider, model_override
from Backend.persona_engine.perception_v1 import project_history


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, type=Path,
                        help='Path to an exploration_* results folder')
    parser.add_argument('--provider', choices=[provider().name], default=provider().name)
    parser.add_argument('--model', help='Gemini model ID')
    args = parser.parse_args()
    if not args.run.is_dir():
        parser.error('Run folder does not exist')
    with model_override(args.model):
        return _run(args, parser)


def _run(args, parser):
    persona = json.loads((args.run / 'persona.json').read_text(encoding='utf-8'))
    history = json.loads((args.run / 'history.json').read_text(encoding='utf-8'))
    if not history:
        parser.error('Saved run contains no actions to review')
    report_path = args.run / 'report.json'
    report = json.loads(report_path.read_text(encoding='utf-8'))
    from Backend.persona_engine.resolver import public_context
    persona = public_context(dict(persona, task=report.get('task') or persona.get('task')))
    report['actions_recorded'] = len(history)
    print(f"Reviewing {len(history)} saved actions with {args.provider}...", flush=True)
    try:
        projected = project_history(history, (report.get('perception_policy') or {}).get('policy_key'))
        review = clean_review(review_run(persona, projected, None), history, report.get('outcome_verification'), args.run)
    except Exception as exc:
        report['review_disposition'] = getattr(exc, 'review_disposition', 'provider_failure' if isinstance(exc, ModelRequestError) else 'processing_failure')
        report['review_status'] = 'unavailable'
        report['review_error'] = str(exc)
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
        raise SystemExit(f'Review did not finish: {exc}')
    apply_review(report, review)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"Persona experience review saved: {report_path} "
          f"({len(report['findings'])} candidate issues)")


if __name__ == '__main__':
    main()
