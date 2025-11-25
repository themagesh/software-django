from datetime import timedelta

from django.test import SimpleTestCase
from django.utils import timezone

from .scoring import CircularDependencyError, Strategy, score_tasks


class ScoringEngineTests(SimpleTestCase):
    def setUp(self):
        self.today = timezone.now().date()

    def _base_task(self, **overrides):
        data = {
            "id": "t1",
            "title": "Base Task",
            "due_date": self.today + timedelta(days=3),
            "estimated_hours": 4,
            "importance": 5,
            "dependencies": [],
        }
        data.update(overrides)
        return data

    def test_overdue_tasks_get_urgency_boost(self):
        overdue = self._base_task(id="overdue", due_date=self.today - timedelta(days=1))
        future = self._base_task(id="future", due_date=self.today + timedelta(days=10))

        results = score_tasks([overdue, future], Strategy.SMART)
        self.assertEqual(results[0]["id"], "overdue")
        self.assertGreater(results[0]["score"], results[1]["score"])

    def test_fast_strategy_prefers_low_effort(self):
        quick = self._base_task(id="quick", estimated_hours=1)
        long = self._base_task(id="long", estimated_hours=12)

        results = score_tasks([quick, long], Strategy.FAST)
        self.assertEqual(results[0]["id"], "quick")
        self.assertGreater(results[0]["score"], results[1]["score"])

    def test_circular_dependencies_raise_error(self):
        a = self._base_task(id="a", dependencies=["b"])
        b = self._base_task(id="b", dependencies=["a"])

        with self.assertRaises(CircularDependencyError):
            score_tasks([a, b], Strategy.SMART)
