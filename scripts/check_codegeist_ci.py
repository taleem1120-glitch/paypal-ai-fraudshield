"""Read-only gate for an exact Codegeist engineering revision's latest push CI."""
import argparse
import json
import re
from pathlib import Path

BRANCH = 'engineering/codegeist-final-validation'
WORKFLOWS = ('tests.yml', 'codegeist-engineering-validation.yml')


def latest_success(pages, revision):
    if not isinstance(pages, list) or not pages:
        raise ValueError('Missing CI pages')
    runs = []
    for page in pages:
        if not isinstance(page, dict) or not isinstance(page.get('workflow_runs'), list):
            raise ValueError('Invalid CI page')
        for run in page['workflow_runs']:
            if not isinstance(run, dict):
                raise ValueError('Invalid CI run')
            if (run.get('head_sha'), run.get('head_branch'), run.get('event')) != (revision, BRANCH, 'push'):
                continue
            if type(run.get('id')) is not int or run['id'] < 1 or type(run.get('run_attempt')) is not int or run['run_attempt'] < 1:
                raise ValueError('Invalid CI run identity')
            runs.append(run)
    if not runs:
        raise ValueError('No matching push CI')
    # A new run or rerun must not be masked by an older successful result.
    rank = lambda run: (run['id'], run['run_attempt'])
    latest = max(runs, key=rank)
    if sum(rank(run) == rank(latest) for run in runs) != 1:
        raise ValueError('Ambiguous CI run identity')
    if latest.get('status') != 'completed' or latest.get('conclusion') != 'success':
        raise ValueError('Latest matching CI has not succeeded')
    return {'run_id': latest['id'], 'run_attempt': latest['run_attempt']}


def check(revision, expected_revision, workflow_pages):
    if not isinstance(revision, str) or not re.fullmatch(r'[0-9a-f]{40}', revision) or revision != expected_revision:
        raise ValueError('Exact authorized revision required')
    if set(workflow_pages) != set(WORKFLOWS):
        raise ValueError('Both required workflows must be checked')
    return {'revision': revision, 'branch': BRANCH, 'scope': 'push_ci_only',
            'workflows': {name: latest_success(workflow_pages[name], revision) for name in WORKFLOWS}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--expected-revision', required=True)
    parser.add_argument('--reports', required=True, type=Path)
    args = parser.parse_args()
    try:
        result = check(args.revision, args.expected_revision,
                       {name: json.loads((args.reports / (name + '.json')).read_text()) for name in WORKFLOWS})
    except (OSError, ValueError, TypeError) as exc:
        raise SystemExit('CI gate refused: ' + str(exc)) from None
    print(json.dumps(result, indent=2))
