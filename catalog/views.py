from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction, IntegrityError
from django.db.models import Avg, Count, Exists, OuterRef, Q, Func, CharField, F
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from .models import Film, Favorite, Rating, Director
from .forms import FilmForm, SearchForm, RatingForm, ReviewForm
from .models import Review, Visit, Shelf, Actor, Collection


class CaseFold(Func):
    function = "CASEFOLD"
    output_field = CharField()


def films_for(user):
    films = (
        Film.objects.select_related("director", "owner")
        .prefetch_related("genres")
        .annotate(average=Avg("ratings__score"), votes=Count("ratings"))
    )
    if user.is_authenticated:
        saved = Favorite.objects.filter(user=user, film_id=OuterRef("pk"))
        films = films.annotate(saved=Exists(saved))
    return films


def search(films, term):
    key = term.casefold()
    cast = Actor.objects.alias(key=CaseFold("name")).filter(key__contains=key)
    return films.alias(
        title_key=CaseFold("title"),
        director_key=CaseFold("director__name"),
        original_key=CaseFold("original"),
    ).filter(
        Q(title_key__contains=key)
        | Q(director_key__contains=key)
        | Q(original_key__contains=key)
        | Q(pk__in=Film.objects.filter(actors__in=cast))
    )


def catalog(request, section="home", pk=None):
    folder = None
    films = films_for(request.user)
    if section == "favorites":
        films = films.filter(saved=True)
    if section == "mine":
        films = films.filter(owner=request.user)
    if section in ("seen", "later"):
        films = films.filter(shelves__user=request.user, shelves__status=section)
    if section == "collection":
        folder = get_object_or_404(Collection, user=request.user, pk=pk)
        films = films.filter(collection=folder)
    form = SearchForm(request.GET)
    if form.is_valid():
        data = form.cleaned_data
        if data["q"]:
            films = search(films, data["q"])
        for field in ("year", "director", "genre"):
            if data[field]:
                films = films.filter(
                    **{"genres" if field == "genre" else field: data[field]}
                )
        order = {
            "rating": F("average").desc(nulls_last=True),
            "year": "-year",
            "title": CaseFold("title"),
        }
        films = films.order_by(order.get(data["sort"], "-created"), "-pk")
    else:
        films = films.none()
    page = Paginator(films, 8).get_page(request.GET.get("page"))
    heading = {
        "home": "Каталог фильмов",
        "favorites": "Избранное",
        "mine": "Мои фильмы",
        "seen": "Просмотрено",
        "later": "Хочу посмотреть",
        "collection": folder.title if folder else "",
    }[section]
    return render(
        request,
        "list.html",
        dict(form=form, page=page, heading=heading, section=section, folder=folder),
    )


def detail(request, pk):
    film = get_object_or_404(films_for(request.user), pk=pk)
    status = None
    mine = None
    if request.user.is_authenticated:
        Visit.objects.update_or_create(user=request.user, film=film)
        status = Shelf.objects.filter(user=request.user, film=film).first()
        mine = film.reviews.filter(user=request.user).first()
    reviews = (
        film.reviews.filter(visible=True)
        .select_related("user", "user__profile")
        .annotate(total=Count("likes"))
    )
    if request.user.is_authenticated:
        reviews = reviews.annotate(
            liked=Exists(Review.objects.filter(pk=OuterRef("pk"), likes=request.user))
        )
    similar = (
        films_for(request.user)
        .filter(genres__in=film.genres.all())
        .exclude(pk=pk)
        .distinct()
        .order_by("-average", "pk")[:8]
    )
    vote = (
        film.ratings.filter(user=request.user).first()
        if request.user.is_authenticated
        else None
    )
    return render(
        request,
        "detail.html",
        dict(
            film=film,
            status=status,
            mine=mine,
            reviews=reviews,
            review_form=ReviewForm(instance=mine),
            similar=similar,
            manage=film.can_manage(request.user),
            form=RatingForm(instance=vote),
        ),
    )


def editable(user, pk):
    film = get_object_or_404(Film, pk=pk)
    if not film.can_manage(user):
        raise PermissionDenied
    return film


@login_required
def edit(request, pk=None):
    film = editable(request.user, pk) if pk else Film(owner=request.user)
    form = FilmForm(
        request.POST if request.method == "POST" else None,
        request.FILES or None,
        instance=film,
    )
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                if name := form.cleaned_data["new_director"]:
                    film.director = Director.objects.create(name=name)
                form.save()
        except IntegrityError:
            form.add_error(None, "Данные уже изменились. Проверьте фильм и режиссёра.")
        else:
            messages.success(request, "Карточка сохранена.")
            return redirect("detail", pk=film.pk)
    return render(
        request,
        "form.html",
        dict(
            form=form,
            heading="Редактирование фильма" if pk else "Новый фильм",
            film=film,
        ),
    )


@login_required
def delete(request, pk):
    film = editable(request.user, pk)
    if request.method == "POST":
        film.delete()
        messages.success(request, "Фильм удалён.")
        return redirect("home")
    return render(request, "delete.html", {"film": film})


@login_required
@require_POST
def favorite(request, pk):
    film = get_object_or_404(Film, pk=pk)
    obj, created = Favorite.objects.get_or_create(user=request.user, film=film)
    if not created:
        obj.delete()
    messages.success(
        request, "Добавлено в избранное." if created else "Убрано из избранного."
    )
    return redirect("detail", pk=pk)


@login_required
@require_POST
def rate(request, pk):
    film = get_object_or_404(Film, pk=pk)
    form = RatingForm(request.POST)
    if form.is_valid():
        Rating.objects.update_or_create(
            user=request.user, film=film, defaults={"score": form.cleaned_data["score"]}
        )
        messages.success(request, "Ваша оценка сохранена.")
    else:
        messages.error(request, "Выберите оценку от 1 до 10.")
    return redirect("detail", pk=pk)


def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = UserCreationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect("home")
    return render(
        request, "form.html", dict(form=form, heading="Регистрация", signup=True)
    )
