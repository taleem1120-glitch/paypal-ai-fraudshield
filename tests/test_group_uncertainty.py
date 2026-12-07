import unittest
from enterprise_core.group_uncertainty import paired_group_uncertainty


class GroupUncertaintyTests(unittest.TestCase):
    def test_known_paired_effect(self):
        groups = {str(i): [(True, True, False), (False, False, True)] for i in range(20)}
        result = paired_group_uncertainty(groups)
        self.assertEqual(result['recall_difference_interval'], [1.0, 1.0])
        self.assertEqual(result['false_alert_rate_difference_interval'], [-1.0, -1.0])

    def test_abstentions_remain_in_denominator(self):
        groups = {str(i): [(True, True, False), (True, None, None)] for i in range(20)}
        result = paired_group_uncertainty(groups)
        self.assertEqual(result['recall_difference_interval'], [.5, .5])
        self.assertIsNone(result['false_alert_rate_difference_interval'])

    def test_small_group_count(self):
        result = paired_group_uncertainty({'one': [(True, True, False)] * 100})
        self.assertEqual(result['status'], 'insufficient_groups')
        self.assertIsNone(result['recall_difference_interval'])

    def test_rare_class(self):
        groups = {str(i): [(i == 0, True, False)] for i in range(20)}
        result = paired_group_uncertainty(groups)
        self.assertIsNone(result['recall_difference_interval'])
        self.assertEqual(result['false_alert_rate_difference_interval'], [1., 1.])

    def test_deterministic_order(self):
        groups = {str(i): [(True, i % 2 == 0, False)] for i in range(25)}
        self.assertEqual(paired_group_uncertainty(groups), paired_group_uncertainty(dict(reversed(list(groups.items())))))

    def test_invalid_pair_and_empty_group(self):
        for rows in ([], [(True, None, False)], [(1, True, False)]):
            with self.assertRaises(ValueError):
                paired_group_uncertainty({'one': rows})

    def test_bounded_work(self):
        groups = {str(i): [(True, True, False)] for i in range(2001)}
        self.assertEqual(paired_group_uncertainty(groups)['status'], 'work_limit')
