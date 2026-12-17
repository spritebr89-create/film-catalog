import csv
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse
from django.db.models import Count, Avg
from django.shortcuts import render
from .models import Genre, Film, Review, Rating


@staff_member_required
def dashboard(request):
    genres = Genre.objects.annotate(total=Count("films")).order_by("-total", "name")
    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="genres.csv"'
        response.write("\ufeff")
        writer = csv.writer(response, delimiter=";")
        writer.writerow(["Жанр", "Фильмов"])
        for genre in genres:
            name = genre.name
            writer.writerow(
                [
                    (
                        "'" + name
                        if name.lstrip().startswith(("=", "+", "-", "@"))
                        else name
                    ),
                    genre.total,
                ]
            )
        return response
    stats = Rating.objects.aggregate(score=Avg("score"), votes=Count("pk"))
    return render(
        request,
        "dashboard.html",
        dict(
            genres=genres,
            films=Film.objects.count(),
            reviews=Review.objects.filter(visible=True).count(),
            stats=stats,
            heading="Статистика",
        ),
    )
