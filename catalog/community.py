"""Личные данные и действия со зрительскими отзывами."""

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.db.models import Sum, Count
from django.views.decorators.http import require_POST
from .models import Shelf, Film, Review, Collection, Profile, Genre, Visit, Rating
from .forms import ProfileForm, ReviewForm, CollectionForm
from .views import films_for


@login_required
def profile(request):
    user = request.user
    info, _ = Profile.objects.get_or_create(user=user)
    seen = Film.objects.filter(shelves__user=user, shelves__status="seen")
    stats = seen.aggregate(total=Sum("minutes", default=0), amount=Count("id"))
    genres = (
        Genre.objects.filter(films__in=seen)
        .annotate(n=Count("films"))
        .order_by("-n", "name")[:5]
    )
    history = films_for(user).filter(visits__user=user).order_by("-visits__last")[:8]
    return render(
        request,
        "profile.html",
        dict(
            info=info,
            stats=stats,
            genres=genres,
            history=history,
            collections=Collection.objects.filter(user=user),
            heading="Мой профиль",
            ratings=Rating.objects.filter(user=user).count(),
        ),
    )


@login_required
def settings(request):
    obj, _ = Profile.objects.get_or_create(user=request.user)
    form = ProfileForm(
        request.POST if request.method == "POST" else None,
        request.FILES or None,
        instance=obj,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("profile")
    return render(
        request,
        "form.html",
        dict(form=form, heading="Настройки профиля", personal=True),
    )


@login_required
def collection(request, pk=None):
    obj = (
        get_object_or_404(Collection, user=request.user, pk=pk)
        if pk
        else Collection(user=request.user)
    )
    if request.method == "POST" and pk and "delete" in request.POST:
        obj.delete()
        return redirect("profile")
    form = CollectionForm(
        request.POST if request.method == "POST" else None, instance=obj
    )
    if request.method == "POST" and form.is_valid():
        if (
            Collection.objects.filter(
                user=request.user, title=form.cleaned_data["title"]
            )
            .exclude(pk=pk)
            .exists()
        ):
            form.add_error("title", "Такая подборка уже есть.")
        else:
            form.save()
            return redirect("profile")
    return render(
        request,
        "form.html",
        dict(
            form=form,
            heading="Изменить подборку" if pk else "Новая подборка",
            personal=True,
            collection=obj,
        ),
    )


@login_required
@require_POST
def shelf(request, pk):
    film = get_object_or_404(Film, pk=pk)
    status = request.POST.get("status")
    if status in Shelf.Status.values:
        Shelf.objects.update_or_create(
            user=request.user, film=film, defaults={"status": status}
        )
        messages.success(request, Shelf.Status(status).label)
    elif status == "clear":
        Shelf.objects.filter(user=request.user, film=film).delete()
    return redirect("detail", pk=pk)


@login_required
@require_POST
def review(request, pk):
    film = get_object_or_404(Film, pk=pk)
    existing = Review.objects.filter(user=request.user, film=film).first()
    if existing and not existing.visible:
        messages.error(request, "Отзыв скрыт модератором.")
    elif existing and "delete" in request.POST:
        existing.delete()
    else:
        form = ReviewForm(request.POST, instance=existing)
        if form.is_valid():
            Review.objects.update_or_create(
                user=request.user,
                film=film,
                defaults={"body": form.cleaned_data["body"]},
            )
            messages.success(request, "Отзыв сохранён.")
        else:
            messages.error(request, "Нужен текст от 1 до 1200 символов.")
    return redirect("detail", pk=pk)


@login_required
@require_POST
def like(request, pk):
    item = get_object_or_404(Review, pk=pk, visible=True)
    if item.likes.filter(pk=request.user.pk).exists():
        item.likes.remove(request.user)
    else:
        item.likes.add(request.user)
    return redirect("detail", pk=item.film_id)


@login_required
@require_POST
def clear_history(request):
    Visit.objects.filter(user=request.user).delete()
    return redirect("profile")
