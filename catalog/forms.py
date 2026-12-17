from django import forms
from .models import Director, Film, Genre, Rating, Profile, Review, Collection


class FilmForm(forms.ModelForm):
    new_director = forms.CharField(
        label="Или укажите нового режиссёра", max_length=120, required=False
    )

    class Meta:
        model = Film
        fields = [
            "title",
            "original",
            "year",
            "minutes",
            "director",
            "new_director",
            "genres",
            "description",
            "poster",
            "actors",
        ]
        widgets = {
            "genres": forms.CheckboxSelectMultiple,
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["director"].required = False
        self.fields["director"].empty_label = "Выберите из списка"

    def clean(self):
        data = super().clean()
        name = " ".join(data.get("new_director", "").split())
        director = data.get("director")
        if bool(name) == bool(director):
            raise forms.ValidationError(
                "Выберите режиссёра из списка или заполните только поле нового имени."
            )
        if name:
            if Director.objects.filter(name=name).exists():
                self.add_error("new_director", "Это имя уже есть в списке.")
            data["new_director"] = name
        if (
            director
            and Film.objects.exclude(pk=self.instance.pk)
            .filter(title=data.get("title"), year=data.get("year"), director=director)
            .exists()
        ):
            raise forms.ValidationError("Этот фильм уже есть в каталоге.")
        return data


class RatingForm(forms.ModelForm):
    class Meta:
        model = Rating
        fields = ["score"]


class SearchForm(forms.Form):
    q = forms.CharField(
        required=False,
        max_length=150,
        label="Поиск",
        widget=forms.TextInput(
            attrs={"placeholder": "Фильм, режиссёр, актёр", "type": "search"}
        ),
    )
    genre = forms.ModelChoiceField(
        Genre.objects.all(), required=False, empty_label="Все жанры", label="Жанр"
    )
    director = forms.ModelChoiceField(
        Director.objects.all(),
        required=False,
        empty_label="Все режиссёры",
        label="Режиссёр",
    )
    year = forms.IntegerField(
        required=False,
        min_value=1888,
        max_value=9999,
        label="Год",
        widget=forms.NumberInput(attrs={"placeholder": "Год"}),
    )
    sort = forms.ChoiceField(
        required=False,
        label="Порядок",
        choices=[
            ("new", "По добавлению"),
            ("year", "По году"),
            ("rating", "По оценке"),
            ("title", "По названию"),
        ],
    )


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["nickname", "bio", "avatar"]


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["body"]
        widgets = {
            "body": forms.Textarea(
                attrs={"rows": 3, "placeholder": "Что запомнилось в фильме?"}
            )
        }


class CollectionForm(forms.ModelForm):
    class Meta:
        model = Collection
        fields = ["title", "films"]
        widgets = {"films": forms.CheckboxSelectMultiple}


MOODS = {
    "relax": ("Посмеяться", "Комедия"),
    "think": ("Разгадать тайну", "Детектив"),
    "dream": ("Другой мир", "Фантастика"),
    "love": ("Влюбиться", "Мелодрама"),
    "rush": ("Щекотать нервы", "Триллер"),
    "family": ("Смотреть всей семьёй", "Мультфильм"),
}


class EveningForm(forms.Form):
    mood = forms.ChoiceField(
        label="Настроение",
        choices=[("", "Любое настроение")] + [(k, v[0]) for k, v in MOODS.items()],
        required=False,
    )
    limit = forms.IntegerField(
        label="Сколько минут есть?", min_value=1, max_value=1440, initial=120
    )
