from django.urls import path

from .views import AnalyzeTasksView, TaskSuggestionsView

urlpatterns = [
    path('analyze/', AnalyzeTasksView.as_view(), name='tasks-analyze'),
    path('suggest/', TaskSuggestionsView.as_view(), name='tasks-suggest'),
]

