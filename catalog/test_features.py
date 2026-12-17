from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.contrib.staticfiles import finders
from .models import Film, Profile, Shelf, Visit, Review, Rating, Collection


class FeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo")
        call_command("load_movies")
        cls.viewer = User.objects.create_user("reader")
        cls.other = User.objects.create_user("other")
        cls.film = Film.objects.get(title="Интерстеллар")

    def setUp(self):
        self.client.force_login(self.viewer)
        self.path = f"/films/{self.film.pk}/"

    def test_data_and_posters(self):
        call_command("load_movies")
        self.assertEqual(Film.objects.count(), 64)
        self.assertTrue(
            all(finders.find("posters/" + f.artwork) for f in Film.objects.all())
        )
        self.assertEqual(self.film.duration(), "2 ч 49 мин")

    def test_actor_search(self):
        result = self.client.get("/suggest/", {"q": "mCCONAughey"}).json()
        self.assertIn("Интерстеллар", [f["title"] for f in result["films"]])
        self.assertContains(self.client.get("/catalog/?q=interstellar"), "Интерстеллар")

    def test_home(self):
        self.client.logout()
        self.assertContains(self.client.get("/"), "Выбор редакции")
        self.assertContains(self.client.get("/catalog/?page=8"), "8 из 8")

    def test_recommendations(self):
        self.client.post(self.path + "rate/", {"score": 9})
        rows = self.client.get("/").context["rows"]
        picks = rows[0][1]
        self.assertTrue(picks)
        self.assertNotIn(self.film, picks)
        for f in picks:
            self.assertTrue(set(f.genres.all()) & set(self.film.genres.all()))

    def test_evening(self):
        url = "/evening/?limit=140&mood=think"
        f = self.client.get(url).context["choice"]
        self.assertLessEqual(f.minutes, 140)
        self.assertTrue(f.genres.filter(name="Детектив").exists())
        self.assertNotEqual(
            f, self.client.get(url + "&skip=" + str(f.pk)).context["choice"]
        )
        self.assertIsNone(self.client.get("/evening/?limit=1").context["choice"])

    def test_seen_excluded(self):
        Film.objects.exclude(pk=self.film.pk).delete()
        self.client.post(self.path + "shelf/", {"status": "seen"})
        self.assertIsNone(self.client.get("/evening/?limit=200").context["choice"])

    def test_shelf(self):
        for status in ("later", "seen", "fake"):
            self.client.post(self.path + "shelf/", {"status": status})
        self.assertEqual(Shelf.objects.get().status, "seen")
        self.assertEqual(self.client.get("/profile/").context["stats"]["total"], 169)
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get("/seen/"), "Интерстеллар")

    def test_history(self):
        for _ in range(2):
            self.client.get(self.path)
        self.assertEqual(Visit.objects.count(), 1)
        self.client.post("/profile/clear/")
        self.assertFalse(Visit.objects.exists())

    def test_profile(self):
        self.client.post("/profile/edit/", dict(nickname="Киноман", bio="Тест"))
        self.assertEqual(Profile.objects.get().user, self.viewer)
        self.assertContains(self.client.get("/profile/"), "Киноман")

    def test_collections(self):
        self.client.post(
            "/collections/new/", {"title": "Космос", "films": [self.film.pk]}
        )
        item = Collection.objects.get()
        url = f"/collections/{item.pk}/"
        self.assertContains(self.client.get(url), "Интерстеллар")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(
            self.client.post(url + "edit/", {"delete": "1"}).status_code, 404
        )
        self.assertTrue(Collection.objects.exists())

    def test_reviews(self):
        for body in ["Первый вариант", "Новый текст"]:
            self.client.post(self.path + "review/", {"body": body})
        review = Review.objects.get()
        self.assertEqual(review.body, "Новый текст")
        self.client.force_login(self.other)
        self.client.post(f"/reviews/{review.pk}/like/")
        self.assertTrue(review.likes.filter(pk=self.other.pk).exists())
        self.assertContains(self.client.get(self.path), "Новый текст")
        review.visible = False
        review.save()
        self.assertNotContains(self.client.get(self.path), "Новый текст")

    def test_quiz(self):
        self.client.get("/quiz/")
        answer = self.client.session["quiz"]["id"]
        self.client.post("/quiz/", {"answer": answer})
        self.assertEqual(self.client.session["wins"], 1)

    def test_dashboard(self):
        self.assertEqual(self.client.get("/dashboard/").status_code, 302)
        self.viewer.is_staff = True
        self.viewer.save()
        self.assertContains(self.client.get("/dashboard/"), "64")
        self.assertIn(
            "Драма", self.client.get("/dashboard/?export=csv").content.decode()
        )
