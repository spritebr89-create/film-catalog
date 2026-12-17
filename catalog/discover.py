"""Подборки для главной страницы и поиск фильма на вечер."""

import random
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render
from .models import Film, Genre, Shelf
from .forms import EveningForm, MOODS
from .views import films_for, search, catalog


def unseen(films, user):
    if user.is_authenticated:
        seen = Shelf.objects.filter(user=user, status="seen").values("film_id")
        return films.exclude(pk__in=seen)
    return films


def home(request):
    if request.GET:
        return catalog(request)
    films = films_for(request.user)
    hero = films.filter(artwork="m21.jpg").first() or films.first()
    picks = []
    if request.user.is_authenticated:
        # Жанры избранных фильмов и тех, которым зритель дал 8–10.
        liked = Film.objects.filter(
            Q(favorites__user=request.user)
            | Q(ratings__user=request.user, ratings__score__gte=8)
        )
        genres = Genre.objects.filter(films__in=liked)
        picks = (
            unseen(films, request.user)
            .filter(genres__in=genres)
            .exclude(pk__in=liked)
            .distinct()
            .order_by("-average", "-pk")[:10]
        )
    rows = [
        ("Вам может понравиться", picks),
        (
            "Выбор редакции",
            films.filter(artwork__endswith=".jpg")
            .exclude(artwork="m21.jpg")
            .order_by("-pk")[:12],
        ),
        (
            "Высокие оценки",
            films.filter(votes__gt=0).order_by("-average", "-votes", "pk")[:12],
        ),
        (
            "Уложиться в полтора часа",
            films.filter(minutes__lte=90).order_by("minutes")[:12],
        ),
        ("Последние добавления", films.order_by("-created")[:12]),
    ]
    return render(
        request,
        "home.html",
        dict(
            hero=hero,
            rows=rows,
            heading="Главная",
            section="front",
            genres=Genre.objects.all(),
        ),
    )


def evening(request):
    form = EveningForm(request.GET or None)
    choice = None
    reason = ""
    if form.is_valid():
        limit = form.cleaned_data["limit"]
        mood = form.cleaned_data["mood"]
        pool = unseen(films_for(request.user), request.user).filter(minutes__lte=limit)
        if mood:
            genre = MOODS[mood][1]
            pool = pool.filter(genres__name=genre)
            reason = f"Жанр «{genre}». "
        options = list(pool)
        if len(options) > 1:
            options = [f for f in options if str(f.pk) != request.GET.get("skip")]
        if options:
            choice = random.choice(options)
            reason += f"После фильма останется {limit-choice.minutes} мин."
    return render(
        request,
        "evening.html",
        dict(form=form, choice=choice, reason=reason, heading="Кино на вечер"),
    )


def suggest(request):
    term = request.GET.get("q", "").strip()[:150]
    films = search(Film.objects.all(), term)[:6] if term else []
    return JsonResponse(
        {"films": [{"id": f.pk, "title": f.title, "year": f.year} for f in films]}
    )


def quiz(request):
    # В сессии хранится ответ, в форму попадают только четыре варианта.
    result = None
    if request.method == "POST":
        question = request.session.pop("quiz", None)
        if question:
            answer = Film.objects.filter(pk=question["id"]).first()
            if answer:
                ok = request.POST.get("answer") == str(answer.pk)
                result = ("Верно! " if ok else "Ответ — ") + answer.title
                request.session["rounds"] = request.session.get("rounds", 0) + 1
                request.session["wins"] = request.session.get("wins", 0) + int(ok)
    options = list(Film.objects.order_by("?")[:4])
    clue = ""
    if len(options) == 4:
        target = random.choice(options)
        clue = target.description
        request.session["quiz"] = {"id": target.pk}
    return render(
        request,
        "quiz.html",
        dict(options=options, clue=clue, result=result, heading="Угадай фильм"),
    )
