from django.urls import path

from . import views

# Ideas board. `<uuid:pk>` is the idea's id; the short "#12" number is for people.
urlpatterns = [
    path("suggestions/options", views.OptionsView.as_view(), name="suggestions-options"),
    path("suggestions/manage", views.ManageView.as_view(), name="suggestions-manage"),
    path("suggestions", views.BoardView.as_view(), name="suggestions"),
    path("suggestions/<uuid:pk>", views.SuggestionView.as_view(), name="suggestion"),
    path("suggestions/<uuid:pk>/vote", views.VoteView.as_view(), name="suggestion-vote"),
    path(
        "suggestions/<uuid:pk>/comments", views.CommentsView.as_view(), name="suggestion-comments"
    ),
    path(
        "suggestions/<uuid:pk>/comments/<uuid:comment_id>/hide",
        views.CommentHideView.as_view(),
        name="suggestion-comment-hide",
    ),
    path(
        "suggestions/<uuid:pk>/moderate", views.ModerateView.as_view(), name="suggestion-moderate"
    ),
]
