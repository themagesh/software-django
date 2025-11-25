from copy import deepcopy

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .scoring import CircularDependencyError, Strategy, UnknownDependencyError, score_tasks
from .serializers import AnalyzeRequestSerializer, TaskSerializer


class _TaskMemory:
    """Extremely lightweight in-memory cache used for suggest endpoint."""

    def __init__(self):
        self._tasks: list[dict] = []

    def save(self, tasks: list[dict]) -> None:
        self._tasks = deepcopy(tasks)

    @property
    def exists(self) -> bool:
        return bool(self._tasks)

    def load(self) -> list[dict]:
        return deepcopy(self._tasks)


TASK_MEMORY = _TaskMemory()


class AnalyzeTasksView(APIView):
    serializer_class = AnalyzeRequestSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        strategy = Strategy(data["strategy"])

        try:
            scored = score_tasks(data["tasks"], strategy)
        except (CircularDependencyError, UnknownDependencyError, ValueError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        TASK_MEMORY.save(data["tasks"])
        return Response(
            {
                "strategy": strategy.value,
                "strategy_label": strategy.label,
                "count": len(scored),
                "tasks": scored,
            },
            status=status.HTTP_200_OK,
        )


class TaskSuggestionsView(APIView):
    """Return the top three tasks from the last analysis run."""

    serializer_class = TaskSerializer

    def get(self, request):
        if not TASK_MEMORY.exists:
            return Response(
                {"detail": "No tasks analyzed yet. POST to /api/tasks/analyze/ first."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        strategy_value = request.query_params.get("strategy", Strategy.SMART.value)
        try:
            strategy = Strategy(strategy_value)
        except ValueError:
            return Response(
                {"detail": f"Unsupported strategy '{strategy_value}'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        stored_tasks = TASK_MEMORY.load()
        try:
            scored = score_tasks(stored_tasks, strategy)
        except (CircularDependencyError, UnknownDependencyError, ValueError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        top_three = scored[:3]
        return Response(
            {
                "strategy": strategy.value,
                "strategy_label": strategy.label,
                "suggestions": top_three,
                "count": len(top_three),
            }
        )
