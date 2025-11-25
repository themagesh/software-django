from rest_framework import serializers

from .scoring import Strategy


class TaskSerializer(serializers.Serializer):
    id = serializers.CharField(max_length=64)
    title = serializers.CharField(max_length=255)
    due_date = serializers.DateField(required=False, allow_null=True)
    estimated_hours = serializers.FloatField(min_value=0)
    importance = serializers.IntegerField(min_value=1, max_value=10)
    dependencies = serializers.ListField(
        child=serializers.CharField(max_length=64), required=False, allow_empty=True, default=list
    )


class AnalyzeRequestSerializer(serializers.Serializer):
    strategy = serializers.ChoiceField(
        required=False, default=Strategy.SMART.value, choices=[(s.value, s.label) for s in Strategy]
    )
    tasks = TaskSerializer(many=True)

    def validate_tasks(self, value):
        if not value:
            raise serializers.ValidationError("Provide at least one task to analyze.")
        return value

