import tempfile
from io import BytesIO
from PIL import Image
from django.contrib.auth.models import User, Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import transaction, IntegrityError
from django.db.models.deletion import ProtectedError
from django.test import TestCase, Client
from django.urls import reverse
from .models import Film, Director, Genre, Rating, Favorite


class CatalogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("author")
        cls.other = User.objects.create_user("other")
        cls.genre = Genre.objects.create(name="Драма")
        cls.director = Director.objects.create(name="Нина Ким")
        cls.film = Film.objects.create(
            title="Орбита",
            owner=cls.user,
            director=cls.director,
            year=2025,
            minutes=104,
            description="Сюжет",
        )
        cls.film.genres.add(cls.genre)

    def setUp(self):
        self.data = dict(
            title="Причал",
            year=2024,
            minutes=90,
            description="Встреча",
            director=self.director.pk,
            genres=[self.genre.pk],
        )
        self.client.force_login(self.user)

    def url(self, name):
        return reverse(name, args=[self.film.pk])

    def test_signup_and_login(self):
        self.client.logout()
        pw = "Testing.9813.z"
        self.client.post(
            "/signup/", dict(username="student", password1=pw, password2=pw)
        )
        self.assertIn("_auth_user_id", self.client.session)
        self.client.post("/logout/")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertRedirects(
            self.client.post("/login/", dict(username="student", password=pw)), "/"
        )

    def test_guest(self):
        self.client.logout()
        self.assertEqual(self.client.get("/films/new/").status_code, 302)
        self.assertEqual(self.client.get(self.url("detail")).status_code, 200)

    def test_create(self):
        self.client.post("/films/new/", self.data)
        self.assertEqual(Film.objects.get(title="Причал").genres.get(), self.genre)

    def test_new_director(self):
        self.client.post(
            "/films/new/", dict(self.data, director="", new_director="Сергей Орлов")
        )
        self.assertEqual(Film.objects.get(title="Причал").director.name, "Сергей Орлов")

    def test_update(self):
        self.client.post(self.url("edit"), self.data)
        self.film.refresh_from_db()
        self.assertEqual(self.film.title, "Причал")

    def test_delete(self):
        self.client.post(self.url("favorite"))
        self.client.get(self.url("delete"))
        self.assertTrue(Film.objects.exists())
        self.client.post(self.url("delete"))
        self.assertFalse(Film.objects.exists() or Favorite.objects.exists())

    def test_forbidden(self):
        self.client.force_login(self.other)
        for action in ("edit", "delete"):
            self.assertEqual(
                self.client.post(self.url(action), self.data).status_code, 403
            )
        self.assertEqual(Film.objects.get().title, "Орбита")

    def test_moderator(self):
        self.other.user_permissions.set(
            Permission.objects.filter(codename__in=["change_film", "delete_film"])
        )
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url("edit")).status_code, 200)

    def test_search(self):
        for term in ("орбита", "ОРБИТА", "ким"):
            self.assertContains(
                self.client.get("/", dict(q=term, year=2025, genre=self.genre.pk)),
                "Орбита",
            )
        self.assertNotContains(self.client.get("/", dict(q="Ким", year=2021)), "Орбита")

    def test_reject(self):
        for change in [
            dict(year=1870),
            dict(minutes=0),
            dict(title=" "),
            dict(genres=[]),
            dict(new_director="Второй"),
            dict(title="Орбита", year=2025),
            dict(poster=SimpleUploadedFile("fake.png", b"bad")),
        ]:
            self.assertTrue(
                self.client.post("/films/new/", dict(self.data, **change))
                .context["form"]
                .errors
            )
        self.assertEqual(Film.objects.count(), 1)

    def test_poster(self):
        buf = BytesIO()
        Image.new("RGB", (20, 30)).save(buf, "PNG")
        with tempfile.TemporaryDirectory() as folder, self.settings(MEDIA_ROOT=folder):
            self.client.post(
                "/films/new/",
                dict(self.data, poster=SimpleUploadedFile("ok.png", buf.getvalue())),
            )
            self.assertTrue(
                Film.objects.get(title="Причал").cover.startswith("/media/")
            )

    def test_favorite(self):
        self.client.post(self.url("favorite"))
        self.assertContains(self.client.get("/favorites/"), "Орбита")
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get("/favorites/"), "Орбита")
        self.client.force_login(self.user)
        self.client.post(self.url("favorite"))
        self.assertFalse(Favorite.objects.exists())

    def test_rating(self):
        for n in (4, 8, 11):
            self.client.post(self.url("rate"), {"score": n})
        self.assertEqual(Rating.objects.get().score, 8)
        self.client.force_login(self.other)
        self.client.post(self.url("rate"), {"score": 6})
        self.assertEqual(self.client.get(self.url("detail")).context["film"].average, 7)

    def test_database(self):
        with self.assertRaises(ProtectedError):
            self.director.delete()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Rating.objects.create(user=self.user, film=self.film, score=12)

    def test_pages(self):
        for _ in range(2):
            call_command("seed_demo", verbosity=0)
        self.assertEqual(Film.objects.count(), 13)
        self.assertContains(self.client.get("/?sort=rating"), "sort=rating&amp;page=2")
        self.assertEqual(len(self.client.get("/?page=2").context["page"]), 5)

    def test_http(self):
        self.assertEqual(self.client.get(self.url("favorite")).status_code, 405)
        self.assertEqual(self.client.get("/films/999/").status_code, 404)
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.user)
        self.assertEqual(c.post(self.url("delete")).status_code, 403)

    def test_initial_edit(self):
        form = self.client.get(self.url("edit")).context["form"]
        self.assertFalse(form.is_bound)
        self.assertEqual(form["title"].value(), "Орбита")
        self.assertFalse(self.client.get("/films/new/").context["form"].is_bound)
