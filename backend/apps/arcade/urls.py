from django.urls import path

from . import views

urlpatterns = [
    path("arcade/games", views.GamesView.as_view(), name="arcade-games"),
    path("arcade/daily", views.DailyView.as_view(), name="arcade-daily"),
    path("arcade/games/<path:key>/board", views.GameBoardView.as_view(), name="arcade-board"),
    path("arcade/standings", views.StandingsView.as_view(), name="arcade-standings"),
    path("arcade/league", views.LeagueView.as_view(), name="arcade-league"),
    path("arcade/me", views.ProfileView.as_view(), name="arcade-me"),
    path("arcade/settings", views.TenantSettingsView.as_view(), name="arcade-settings"),
    path("arcade/handles/<str:handle>", views.HandleModerationView.as_view(), name="arcade-handle"),
]
