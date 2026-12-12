from django.urls import path

from . import views

urlpatterns = [
    path("workforce/positions", views.PositionListView.as_view(), name="workforce-positions"),
    path(
        "workforce/positions/<uuid:position_id>",
        views.PositionDetailView.as_view(),
        name="workforce-position",
    ),
    path(
        "workforce/positions/<uuid:position_id>/requirements/<uuid:course_id>",
        views.RequirementView.as_view(),
        name="workforce-requirement",
    ),
    path("workforce/matrix", views.MatrixView.as_view(), name="workforce-matrix"),
    path("workforce/employees", views.EmployeeListView.as_view(), name="workforce-employees"),
    path(
        "workforce/employees/<uuid:member_id>",
        views.EmployeeDetailView.as_view(),
        name="workforce-employee",
    ),
    path(
        "workforce/employees/<uuid:member_id>/retake/<uuid:course_id>",
        views.RetakeView.as_view(),
        name="workforce-retake",
    ),
    path("workforce/compliance", views.ComplianceView.as_view(), name="workforce-compliance"),
    path("workforce/team-report", views.TeamReportView.as_view(), name="workforce-team-report"),
    path("workforce/my-team", views.MyTeamView.as_view(), name="workforce-my-team"),
    path("workforce/settings", views.SettingsView.as_view(), name="workforce-settings"),
    path("workforce/templates", views.TemplateModuleListView.as_view(), name="workforce-templates"),
    path(
        "workforce/templates/<slug:module_key>",
        views.TemplateModuleView.as_view(),
        name="workforce-template-module",
    ),
    path(
        "workforce/templates/<slug:module_key>/apply",
        views.TemplateApplyView.as_view(),
        name="workforce-template-apply",
    ),
    path(
        "workforce/pending/<uuid:pending_id>",
        views.PendingView.as_view(),
        name="workforce-pending",
    ),
]
