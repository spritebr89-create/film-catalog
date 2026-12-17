from datetime import date
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
    FileExtensionValidator,
)
from django.db import models
from django.templatetags.static import static


def check_year(value):
    if value > date.today().year + 1:
        raise ValidationError("Допустимы премьеры не позднее следующего года.")


def check_size(file):
    if file.size > 3 * 1024 * 1024:
        raise ValidationError("Размер постера превышает 3 МБ.")


class Genre(models.Model):
    name = models.CharField("Название", max_length=60, unique=True)

    class Meta:
        verbose_name = "жанр"
        verbose_name_plural = "Жанры"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Director(models.Model):
    name = models.CharField("Имя и фамилия", max_length=120, unique=True)

    class Meta:
        verbose_name = "режиссёр"
        verbose_name_plural = "Режиссёры"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Actor(models.Model):
    name = models.CharField("Имя", max_length=120, unique=True)

    class Meta:
        verbose_name = "актёр"
        verbose_name_plural = "Актёры"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Film(models.Model):
    original = models.CharField("Оригинальное название", max_length=180, blank=True)
    actors = models.ManyToManyField(
        Actor, related_name="films", blank=True, verbose_name="Актёры"
    )

    def duration(self):
        hours, minutes = divmod(self.minutes, 60)
        return f"{hours} ч {minutes} мин" if hours else f"{minutes} мин"

    title = models.CharField("Название", max_length=150)
    year = models.PositiveSmallIntegerField(
        "Год выхода", validators=[MinValueValidator(1888), check_year]
    )
    minutes = models.PositiveSmallIntegerField(
        "Длительность в минутах",
        validators=[MinValueValidator(1), MaxValueValidator(1440)],
    )
    director = models.ForeignKey(
        Director,
        on_delete=models.PROTECT,
        related_name="films",
        verbose_name="Режиссёр",
    )
    genres = models.ManyToManyField(Genre, related_name="films", verbose_name="Жанры")
    description = models.TextField("Описание", max_length=3000)
    poster = models.ImageField(
        "Постер",
        upload_to="posters/%Y/%m/",
        blank=True,
        validators=[check_size, FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
        help_text="JPEG, PNG или WebP, до 3 МБ.",
    )
    artwork = models.CharField(max_length=24, editable=False, blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="films",
        verbose_name="Автор карточки",
    )
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created", "-pk"]
        verbose_name = "фильм"
        verbose_name_plural = "Фильмы"
        constraints = [
            models.UniqueConstraint(
                fields=["title", "year", "director"], name="unique_film"
            ),
            models.CheckConstraint(
                condition=models.Q(minutes__range=(1, 1440), year__gte=1888),
                name="film_bounds",
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.year})"

    @property
    def cover(self):
        return (
            self.poster.url
            if self.poster
            else static("posters/" + (self.artwork or "default.svg"))
        )

    def can_manage(self, user):
        return user.is_authenticated and (
            self.owner_id == user.pk
            or user.is_superuser
            or user.has_perms(["catalog.change_film", "catalog.delete_film"])
        )


class Favorite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, verbose_name="Зритель"
    )
    film = models.ForeignKey(
        Film, on_delete=models.CASCADE, related_name="favorites", verbose_name="Фильм"
    )

    class Meta:
        verbose_name = "отметка избранного"
        verbose_name_plural = "Избранное"
        constraints = [
            models.UniqueConstraint(fields=["user", "film"], name="unique_favorite")
        ]

    def __str__(self):
        return f"{self.user} — {self.film}"


class Rating(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, verbose_name="Зритель"
    )
    film = models.ForeignKey(
        Film, on_delete=models.CASCADE, related_name="ratings", verbose_name="Фильм"
    )
    score = models.PositiveSmallIntegerField(
        "Оценка", choices=[(i, str(i)) for i in range(1, 11)]
    )

    class Meta:
        verbose_name = "оценка"
        verbose_name_plural = "Оценки"
        constraints = [
            models.UniqueConstraint(fields=["user", "film"], name="unique_rating"),
            models.CheckConstraint(
                condition=models.Q(score__range=(1, 10)), name="score_bounds"
            ),
        ]

    def __str__(self):
        return f"{self.user} — {self.film}: {self.score}"


class Profile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    nickname = models.CharField("Имя на сайте", max_length=50, blank=True)
    bio = models.CharField("О себе", max_length=250, blank=True)
    avatar = models.ImageField(
        "Аватар",
        upload_to="avatars/",
        blank=True,
        validators=[check_size, FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
    )

    class Meta:
        verbose_name = "профиль"
        verbose_name_plural = "Профили"

    def __str__(self):
        return self.nickname or self.user.username


class Shelf(models.Model):
    class Status(models.TextChoices):
        LATER = "later", "Хочу посмотреть"
        SEEN = "seen", "Просмотрено"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    film = models.ForeignKey(Film, on_delete=models.CASCADE, related_name="shelves")
    status = models.CharField("Статус", max_length=5, choices=Status.choices)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "статус просмотра"
        verbose_name_plural = "Статусы просмотра"
        constraints = [
            models.UniqueConstraint(fields=["user", "film"], name="unique_shelf")
        ]

    def __str__(self):
        return f"{self.user} · {self.film} · {self.get_status_display()}"


class Collection(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField("Название подборки", max_length=60)
    films = models.ManyToManyField(Film, blank=True, verbose_name="Фильмы")

    class Meta:
        verbose_name = "подборка"
        verbose_name_plural = "Подборки"
        constraints = [
            models.UniqueConstraint(fields=["user", "title"], name="unique_collection")
        ]

    def __str__(self):
        return f"{self.user} · {self.title}"


class Review(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    film = models.ForeignKey(Film, on_delete=models.CASCADE, related_name="reviews")
    body = models.TextField("Отзыв", max_length=1200)
    created = models.DateTimeField(auto_now_add=True)
    visible = models.BooleanField("Опубликован", default=True)
    likes = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="liked_reviews"
    )

    class Meta:
        verbose_name = "отзыв"
        verbose_name_plural = "Отзывы"
        ordering = ["-created"]
        constraints = [
            models.UniqueConstraint(fields=["user", "film"], name="unique_review")
        ]

    def __str__(self):
        return f"{self.user} · {self.film}"


class Visit(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    film = models.ForeignKey(Film, on_delete=models.CASCADE, related_name="visits")
    last = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "посещение"
        verbose_name_plural = "История просмотров"
        constraints = [
            models.UniqueConstraint(fields=["user", "film"], name="unique_visit")
        ]

    def __str__(self):
        return f"{self.user} · {self.film}"
