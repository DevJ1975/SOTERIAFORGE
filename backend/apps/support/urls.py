from django.urls import path

from . import views

urlpatterns = [
    path("support/options", views.OptionsView.as_view(), name="support-options"),
    path("support/tickets", views.MyTicketsView.as_view(), name="support-tickets"),
    path("support/tickets/<str:number>", views.TicketView.as_view(), name="support-ticket"),
    path(
        "support/tickets/<str:number>/replies",
        views.ReplyView.as_view(),
        name="support-reply",
    ),
    path("support/problems", views.ProblemView.as_view(), name="support-problem"),
    path("support/inbox", views.InboxView.as_view(), name="support-inbox"),
]
