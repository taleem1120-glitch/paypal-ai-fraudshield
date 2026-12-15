import unittest
from scripts.check_codegeist_ci import BRANCH, WORKFLOWS, check

SHA = 'a' * 40


def run(id=1, attempt=1, **changes):
    return dict(id=id, run_attempt=attempt, head_sha=SHA, head_branch=BRANCH,
                event='push', status='completed', conclusion='success') | changes


def pages(*runs):
    return [{'workflow_runs': list(runs)}]


class CodegeistCIGateTests(unittest.TestCase):
    def setUp(self):
        self.reports = {name: pages(run()) for name in WORKFLOWS}

    def accept(self):
        return check(SHA, SHA, self.reports)

    def test_both_pass(self):
        self.assertEqual(self.accept()['workflows'][WORKFLOWS[0]], {'run_id': 1, 'run_attempt': 1})

    def test_missing_workflow(self):
        del self.reports[WORKFLOWS[1]]
        with self.assertRaises(ValueError): self.accept()

    def test_wrong_revision(self):
        with self.assertRaises(ValueError): check(SHA, 'b'*40, self.reports)

    def test_wrong_branch_commit_or_event(self):
        for change in ({'head_branch':'main'}, {'head_sha':'b'*40}, {'event':'pull_request'}):
            self.reports[WORKFLOWS[1]] = pages(run(**change))
            with self.assertRaises(ValueError): self.accept()

    def test_later_failed_or_pending_run(self):
        for status, conclusion in [('completed','failure'), ('queued',None), ('in_progress',None)]:
            self.reports[WORKFLOWS[1]] = pages(run(),run(2,status=status,conclusion=conclusion))
            with self.assertRaises(ValueError): self.accept()

    def test_failed_rerun(self):
        self.reports[WORKFLOWS[1]] = pages(run(),run(1,2,conclusion='failure'))
        with self.assertRaises(ValueError): self.accept()

    def test_latest_success_across_pages(self):
        self.reports[WORKFLOWS[1]] = pages(run(2,conclusion='failure')) + pages(run(3))
        self.assertEqual(self.accept()['workflows'][WORKFLOWS[1]]['run_id'],3)

    def test_ambiguous_run(self):
        self.reports[WORKFLOWS[1]] = pages(run(),run())
        with self.assertRaises(ValueError): self.accept()

    def test_malformed_report(self):
        for value in ({}, [], [{'workflow_runs':None}], pages(run(id=True))):
            self.reports[WORKFLOWS[1]] = value
            with self.assertRaises(ValueError): self.accept()


if __name__ == '__main__':
    unittest.main()
