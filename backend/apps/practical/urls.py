from django.urls import path

from .views import ChecklistView, EvaluationsView, EvaluationView

urlpatterns = [
    path("checklist", ChecklistView.as_view(), name="practical-checklist"),
    path("evaluations", EvaluationsView.as_view(), name="practical-evaluations"),
    path(
        "evaluations/<uuid:evaluation_id>",
        EvaluationView.as_view(),
        name="practical-evaluation",
    ),
]
