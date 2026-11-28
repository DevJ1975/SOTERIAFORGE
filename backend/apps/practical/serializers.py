from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import OverallResult, SkillResult, TruckType
from .skills import SKILL_IDS, SKILL_NAMES


class PersonSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    displayName = serializers.CharField(source="display_name")
    email = serializers.EmailField()


class SkillResultSerializer(serializers.Serializer):
    id = serializers.CharField()
    name = serializers.CharField()
    result = serializers.ChoiceField(choices=SkillResult.choices)
    note = serializers.CharField(allow_blank=True)


class EvaluationSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    operator = PersonSerializer()
    evaluator = PersonSerializer()
    courseId = serializers.UUIDField(source="course_id", allow_null=True)
    courseTitle = serializers.SerializerMethodField()
    truckType = serializers.ChoiceField(source="truck_type", choices=TruckType.choices)
    truckTypeLabel = serializers.CharField(source="get_truck_type_display")
    truckModel = serializers.CharField(source="truck_model")
    site = serializers.CharField()
    trainingDate = serializers.DateField(source="training_date")
    evaluationDate = serializers.DateField(source="evaluation_date")
    skills = serializers.SerializerMethodField()
    result = serializers.ChoiceField(choices=OverallResult.choices)
    notes = serializers.CharField()
    nextEvaluationDue = serializers.DateField(source="next_evaluation_due")
    supersedesId = serializers.UUIDField(source="supersedes_id", allow_null=True)
    supersededById = serializers.SerializerMethodField()
    createdAt = serializers.DateTimeField(source="created_at")

    def get_courseTitle(self, evaluation) -> str | None:
        return evaluation.course.title if evaluation.course_id else None

    @staticmethod
    def _skills(evaluation) -> list[dict]:
        stored = evaluation.skills or {}
        return [
            {
                "id": skill_id,
                "name": SKILL_NAMES[skill_id],
                "result": (stored.get(skill_id) or {}).get("result", SkillResult.NOT_OBSERVED),
                "note": (stored.get(skill_id) or {}).get("note", ""),
            }
            for skill_id in SKILL_IDS
        ]

    @extend_schema_field(SkillResultSerializer(many=True))
    def get_skills(self, evaluation) -> list[dict]:
        return self._skills(evaluation)

    def get_supersededById(self, evaluation) -> str | None:
        corrected = getattr(evaluation, "superseded_by", None)
        return str(corrected.pk) if corrected is not None else None


class SkillInputSerializer(serializers.Serializer):
    id = serializers.ChoiceField(choices=SKILL_IDS)
    result = serializers.ChoiceField(choices=SkillResult.choices)
    note = serializers.CharField(max_length=500, allow_blank=True, required=False, default="")


class EvaluationCreateSerializer(serializers.Serializer):
    operatorId = serializers.UUIDField()
    courseId = serializers.UUIDField(required=False, allow_null=True, default=None)
    truckType = serializers.ChoiceField(choices=TruckType.choices)
    truckModel = serializers.CharField(max_length=200, allow_blank=True, required=False, default="")
    site = serializers.CharField(max_length=200, allow_blank=True, required=False, default="")
    trainingDate = serializers.DateField()
    evaluationDate = serializers.DateField()
    skills = SkillInputSerializer(many=True)
    notes = serializers.CharField(max_length=4000, allow_blank=True, required=False, default="")
    supersedesId = serializers.UUIDField(required=False, allow_null=True, default=None)

    def validate_skills(self, skills):
        ids = [skill["id"] for skill in skills]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Each skill can appear only once.")
        missing = [skill_id for skill_id in SKILL_IDS if skill_id not in ids]
        if missing:
            raise serializers.ValidationError(
                f"Record a result for all nine skills (missing {', '.join(missing)})."
            )
        return skills

    def validate(self, data):
        if data["trainingDate"] > data["evaluationDate"]:
            raise serializers.ValidationError(
                {"trainingDate": "Training can't be after the evaluation."}
            )
        return data


class SkillDefinitionSerializer(serializers.Serializer):
    id = serializers.CharField()
    name = serializers.CharField()


class ChoiceSerializer(serializers.Serializer):
    id = serializers.CharField()
    label = serializers.CharField()


class ChecklistSerializer(serializers.Serializer):
    skills = SkillDefinitionSerializer(many=True)
    truckTypes = ChoiceSerializer(many=True)
    results = ChoiceSerializer(many=True)
    reEvaluationYears = serializers.IntegerField()
