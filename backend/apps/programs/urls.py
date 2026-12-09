from django.urls import path

from . import views

urlpatterns = [
    # Public: the storefront landing page.
    path("public/programs", views.PublicProgramListView.as_view(), name="public-programs"),
    path(
        "public/programs/<str:slug>",
        views.PublicProgramDetailView.as_view(),
        name="public-program",
    ),
    path(
        "public/offerings/<uuid:offering_id>/register",
        views.PublicRegisterView.as_view(),
        name="public-register",
    ),
    # Academy members.
    path("programs/mine", views.MyProgramsView.as_view(), name="my-programs"),
    path(
        "programs/offerings/<uuid:offering_id>/register",
        views.RegisterView.as_view(),
        name="program-register",
    ),
    path(
        "programs/registrations/<uuid:registration_id>/attendees",
        views.AttendeeView.as_view(),
        name="program-attendees",
    ),
    path(
        "programs/registrations/<uuid:registration_id>/attendees/<uuid:member_id>/pin",
        views.AttendeePinView.as_view(),
        name="program-attendee-pin",
    ),
    path(
        "programs/invites/<uuid:invite_id>",
        views.SeatInviteView.as_view(),
        name="program-seat-invite",
    ),
    # Superadmin scheduling.
    path("programs/admin/programs", views.AdminProgramListView.as_view(), name="admin-programs"),
    path(
        "programs/admin/programs/<uuid:program_id>",
        views.AdminProgramDetailView.as_view(),
        name="admin-program",
    ),
    path(
        "programs/admin/programs/<uuid:program_id>/offerings",
        views.AdminOfferingListView.as_view(),
        name="admin-offerings",
    ),
    path(
        "programs/admin/offerings/<uuid:offering_id>",
        views.AdminOfferingDetailView.as_view(),
        name="admin-offering",
    ),
    path(
        "programs/admin/offerings/<uuid:offering_id>/live-classes",
        views.AdminLiveClassListView.as_view(),
        name="admin-live-classes",
    ),
    path(
        "programs/admin/live-classes/<uuid:live_class_id>",
        views.AdminLiveClassDetailView.as_view(),
        name="admin-live-class",
    ),
    path(
        "programs/admin/offerings/<uuid:offering_id>/registrations",
        views.AdminRegistrationListView.as_view(),
        name="admin-registrations",
    ),
    path("programs/admin/courses", views.AdminCourseOptionsView.as_view(), name="admin-courses"),
]
