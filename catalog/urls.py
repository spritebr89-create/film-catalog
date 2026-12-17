from django.urls import path
from django.contrib.auth.decorators import login_required
from . import views, discover, community, reports

urlpatterns = [
    path("", discover.home, name="home"),
    path("catalog/", views.catalog, name="catalog"),
    path("evening/", discover.evening, name="evening"),
    path("quiz/", discover.quiz, name="quiz"),
    path("suggest/", discover.suggest, name="suggest"),
    path("profile/", community.profile, name="profile"),
    path("profile/edit/", community.settings, name="settings"),
    path("profile/clear/", community.clear_history, name="clear"),
    path("seen/", login_required(views.catalog), {"section": "seen"}, name="seen"),
    path("later/", login_required(views.catalog), {"section": "later"}, name="later"),
    path("collections/new/", community.collection, name="new_collection"),
    path("collections/<int:pk>/edit/", community.collection, name="edit_collection"),
    path(
        "collections/<int:pk>/",
        login_required(views.catalog),
        {"section": "collection"},
        name="collection",
    ),
    path("films/<int:pk>/shelf/", community.shelf, name="shelf"),
    path("films/<int:pk>/review/", community.review, name="review"),
    path("reviews/<int:pk>/like/", community.like, name="like"),
    path("dashboard/", reports.dashboard, name="dashboard"),
    path(
        "favorites/",
        login_required(views.catalog),
        {"section": "favorites"},
        name="favorites",
    ),
    path("mine/", login_required(views.catalog), {"section": "mine"}, name="mine"),
    path("signup/", views.signup, name="signup"),
    path("films/new/", views.edit, name="create"),
    path("films/<int:pk>/", views.detail, name="detail"),
    path("films/<int:pk>/edit/", views.edit, name="edit"),
    path("films/<int:pk>/delete/", views.delete, name="delete"),
    path("films/<int:pk>/favorite/", views.favorite, name="favorite"),
    path("films/<int:pk>/rate/", views.rate, name="rate"),
]
