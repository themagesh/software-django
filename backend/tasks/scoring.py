from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Dict, Iterable, List, Sequence

from django.utils import timezone


class Strategy(str, Enum):
    FAST = "fast"
    IMPACT = "impact"
    DEADLINE = "deadline"
    SMART = "smart"

    @property
    def label(self) -> str:
        return {
            Strategy.FAST: "Fastest Wins",
            Strategy.IMPACT: "High Impact",
            Strategy.DEADLINE: "Deadline Driven",
            Strategy.SMART: "Smart Balance",
        }[self]


STRATEGY_WEIGHTS: Dict[Strategy, Dict[str, float]] = {
    Strategy.FAST: {"urgency": 0.2, "importance": 0.2, "effort": 0.45, "dependencies": 0.15},
    Strategy.IMPACT: {"urgency": 0.2, "importance": 0.55, "effort": 0.1, "dependencies": 0.15},
    Strategy.DEADLINE: {"urgency": 0.55, "importance": 0.2, "effort": 0.1, "dependencies": 0.15},
    Strategy.SMART: {"urgency": 0.35, "importance": 0.35, "effort": 0.15, "dependencies": 0.15},
}


@dataclass(frozen=True)
class TaskInput:
    task_id: str
    title: str
    due_date: date | None
    estimated_hours: float
    importance: int
    dependencies: Sequence[str]


class CircularDependencyError(ValueError):
    """Raised when circular dependencies are detected."""


class UnknownDependencyError(ValueError):
    """Raised when dependencies reference missing tasks."""


def _urgency_component(task: TaskInput, today: date) -> float:
    if not task.due_date:
        return 0.4
    delta = (task.due_date - today).days
    if delta <= 0:
        # Past due or due today
        return 1.0
    # Scale linearly until 30 days, then taper off
    delta = min(delta, 30)
    return max(0.1, 1 - (delta / 30))


def _importance_component(task: TaskInput) -> float:
    return max(0.1, min(task.importance, 10) / 10)


def _effort_component(task: TaskInput) -> float:
    hours = max(task.estimated_hours, 0)
    # Favors tasks <= 16h, then flattens
    normalized = max(0.05, 1 - min(hours, 16) / 16)
    return normalized


def _dependency_component(task: TaskInput, dependents_count: Dict[str, int], total_tasks: int) -> float:
    blocked = dependents_count.get(task.task_id, 0)
    if total_tasks <= 1:
        return 0.0
    return min(1.0, blocked / (total_tasks - 1))


def _build_dependents_map(tasks: Sequence[TaskInput]) -> Dict[str, List[str]]:
    tasks_by_id = {task.task_id: task for task in tasks}
    dependents: Dict[str, List[str]] = {task.task_id: [] for task in tasks}
    for task in tasks:
        for dep in task.dependencies:
            if dep not in tasks_by_id:
                raise UnknownDependencyError(f"Task '{task.task_id}' depends on missing task '{dep}'.")
            dependents.setdefault(dep, []).append(task.task_id)
    return dependents


def _detect_cycles(tasks: Sequence[TaskInput]) -> None:
    graph = {task.task_id: list(task.dependencies) for task in tasks}
    visiting: set[str] = set()
    visited: set[str] = set()

    def dfs(node: str) -> None:
        if node in visiting:
            raise CircularDependencyError(f"Circular dependency detected near '{node}'.")
        if node in visited:
            return
        visiting.add(node)
        for neighbor in graph.get(node, []):
            dfs(neighbor)
        visiting.remove(node)
        visited.add(node)

    for node in graph:
        if node not in visited:
            dfs(node)


def _count_dependents(dependents_map: Dict[str, List[str]]) -> Dict[str, int]:
    memo: Dict[str, int] = {}

    def count(node: str) -> int:
        if node in memo:
            return memo[node]
        children = dependents_map.get(node, [])
        total = len(children)
        for child in children:
            total += count(child)
        memo[node] = total
        return total

    return {node: count(node) for node in dependents_map}


def _build_explanation(task: TaskInput, components: Dict[str, float], dependents: int) -> str:
    hints: List[str] = []
    if components["urgency"] >= 0.8:
        hints.append("Due soon")
    elif task.due_date is None:
        hints.append("No due date provided")
    if components["importance"] >= 0.8:
        hints.append("High importance")
    if components["effort"] >= 0.7:
        hints.append("Quick win")
    if dependents > 0:
        hints.append(f"Unblocks {dependents} task(s)")
    if not hints:
        hints.append("Balanced priority factors")
    return "; ".join(hints)


def _band(score: float) -> str:
    if score >= 0.75:
        return "High"
    if score >= 0.5:
        return "Medium"
    return "Low"


def score_tasks(task_dicts: Iterable[dict], strategy: Strategy = Strategy.SMART) -> List[dict]:
    tasks: List[TaskInput] = [
        TaskInput(
            task_id=item["id"],
            title=item["title"],
            due_date=item.get("due_date"),
            estimated_hours=float(item["estimated_hours"]),
            importance=int(item["importance"]),
            dependencies=item.get("dependencies", []),
        )
        for item in task_dicts
    ]
    task_ids = [task.task_id for task in tasks]
    if len(task_ids) != len(set(task_ids)):
        raise ValueError("Task IDs must be unique.")

    _detect_cycles(tasks)
    dependents_map = _build_dependents_map(tasks)
    dependents_count = _count_dependents(dependents_map)
    weights = STRATEGY_WEIGHTS[strategy]
    today = timezone.now().date()
    total_tasks = len(tasks)

    scored: List[dict] = []
    for task in tasks:
        components = {
            "urgency": _urgency_component(task, today),
            "importance": _importance_component(task),
            "effort": _effort_component(task),
            "dependencies": _dependency_component(task, dependents_count, total_tasks),
        }
        score = sum(components[key] * weights[key] for key in weights)
        explanation = _build_explanation(task, components, dependents_count.get(task.task_id, 0))
        scored.append(
            {
                "id": task.task_id,
                "title": task.title,
                "due_date": task.due_date,
                "estimated_hours": task.estimated_hours,
                "importance": task.importance,
                "dependencies": list(task.dependencies),
                "score": round(score, 3),
                "priority_band": _band(score),
                "explanation": explanation,
                "components": components,
                "strategy": strategy.value,
                "strategy_label": strategy.label,
            }
        )

    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored

