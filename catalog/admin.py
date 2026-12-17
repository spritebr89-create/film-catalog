from django.contrib import admin
from .models import Film, Genre, Director, Rating, Favorite

admin.site.site_header = "Кадр · Управление каталогом"


@admin.register(Film)
class FilmAdmin(admin.ModelAdmin):
    list_display = ("title", "year", "director", "owner")
    list_filter = ("genres", "year")
    search_fields = ("title", "director__name")
    filter_horizontal = ("genres", "actors")
    list_select_related = ("director", "owner")


@admin.register(Genre, Director)
class ReferenceAdmin(admin.ModelAdmin):
    search_fields = ("name",)


@admin.register(Rating, Favorite)
class ActivityAdmin(admin.ModelAdmin):
    search_fields = ("user__username", "film__title")
    list_select_related = ("user", "film")


from .models import Actor, Profile, Review, Collection, Visit, Shelf

admin.site.register(Actor, ReferenceAdmin)
admin.site.register([Profile, Collection, Visit, Shelf])


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("film", "user", "visible", "created")
    list_editable = ("visible",)
    list_filter = ("visible",)
    search_fields = ("body", "user__username", "film__title")
