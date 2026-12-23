from datetime import date
from unittest import TestCase
from unittest.mock import Mock

from google.api_core.exceptions import Conflict

from shared.seed_practice import fixtures, seed


class TestPractice(TestCase):
    def test_fixture_keys_and_dates(self):
        data = fixtures(date(2026, 1, 12))
        self.assertEqual({k: len(v[1]) for k, v in data.items()},
                         dict(departments=10, employees=100, salaries=1000, attendance=2000))
        staff = {r["employee_id"] for r in data["employees"][1]}
        self.assertEqual(len(staff), 100)
        for name, field in [("salaries", "paid_at"), ("attendance", "work_date")]:
            rows = data[name][1]
            self.assertEqual(len({(r["employee_id"], r[field]) for r in rows}), len(rows))
            self.assertEqual({r["employee_id"] for r in rows}, staff)
        self.assertEqual(max(r["paid_at"] for r in data["salaries"][1]), "2025-12-31")
        self.assertTrue(all(date.fromisoformat(r["work_date"]).weekday() < 5 for r in data["attendance"][1]))

    def test_existing_dataset_is_untouched(self):
        client = Mock(project="practice-test")
        client.create_dataset.side_effect = Conflict("exists")
        with self.assertRaises(Conflict):
            seed(client, "asia-south2", date.today())
        client.load_table_from_json.assert_not_called()
