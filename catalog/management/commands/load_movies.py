import json
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model
from django.db import transaction
from catalog.models import Film, Actor, Director, Genre, Rating


class Command(BaseCommand):
    help = "Загрузить демонстрационную подборку известных фильмов после seed_demo."

    @transaction.atomic
    def handle(self, *args, **options):
        users = list(
            get_user_model()
            .objects.filter(
                username__in=["cinema_demo", "demo_viewer_1", "demo_viewer_2"]
            )
            .order_by("username")
        )
        if len(users) != 3 or any(u.has_usable_password() for u in users):
            raise CommandError("Сначала запустите seed_demo.")
        path = Path(__file__).resolve().parents[2] / "movies.json"
        added = 0
        for i, row in enumerate(reversed(json.loads(path.read_text(encoding="utf8")))):
            director, _ = Director.objects.get_or_create(name=row["director"])
            film, created = Film.objects.get_or_create(
                title=row["title"],
                year=row["year"],
                director=director,
                defaults=dict(
                    owner=users[0],
                    original=row["original"],
                    minutes=row["minutes"],
                    artwork=row["artwork"],
                    description=row["description"],
                ),
            )
            if not created:
                continue
            added += 1
            film.genres.set(
                [Genre.objects.get_or_create(name=g)[0] for g in row["genres"]]
            )
            film.actors.set(
                [Actor.objects.get_or_create(name=a)[0] for a in row["actors"]]
            )
            for j, user in enumerate(users):
                Rating.objects.create(
                    user=user,
                    film=film,
                    score=10 - ((i + j * 3) % 5 if j != 1 else i % 3),
                )
        self.stdout.write(f"Добавлено фильмов: {added}")
