import os
import tempfile
import unittest

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["ADMIN_KEY"] = "secret"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp()

from fastapi.testclient import TestClient  # noqa: E402
import main  # noqa: E402

client = TestClient(main.app)
GOOD = {"name": "Test Lodge", "category": "Hotel", "area": "Wurukum",
        "price": "12000", "phone": "08031234567", "description": "Nice"}


class AppTests(unittest.TestCase):
    def test_home_ok(self):
        self.assertEqual(client.get("/").status_code, 200)

    def test_empty_and_space_search(self):
        self.assertEqual(client.get("/?q=%20%20%20").status_code, 200)

    def test_bad_max_price_does_not_crash(self):
        r = client.get("/?max_price=abc")
        self.assertEqual(r.status_code, 200)
        self.assertIn("must be a number", r.text)

    def test_unknown_page_404(self):
        self.assertEqual(client.get("/hotelz").status_code, 404)

    def test_bad_and_missing_id_404(self):
        self.assertEqual(client.get("/place/abc").status_code, 404)
        self.assertEqual(client.get("/place/99999").status_code, 404)

    def test_bad_rating_rejected(self):
        for bad in ["0", "6", "abc", ""]:
            r = client.post("/place/1/review", data={"rating": bad})
            self.assertEqual(r.status_code, 400, bad)

    def test_good_review(self):
        r = client.post("/place/1/review", data={"rating": "5", "author": "Ada", "comment": "Great"},
                        follow_redirects=False)
        self.assertEqual(r.status_code, 303)

    def test_invalid_phone_rejected(self):
        self.assertEqual(client.post("/add", data={**GOOD, "phone": "123"}).status_code, 400)

    def test_script_is_escaped(self):
        client.post("/add", data={**GOOD, "name": "<script>x</script> Spot", "area": "Gboko Rd"})
        main_conn = main.get_conn()
        main_conn.execute("UPDATE places SET approved=1")
        main_conn.commit()
        main_conn.close()
        self.assertNotIn("<script>x", client.get("/").text)

    def test_pending_hidden_until_approved_and_duplicate_blocked(self):
        client.post("/add", data={**GOOD, "name": "Hidden Inn", "area": "Modern Market"})
        self.assertNotIn("Hidden Inn", client.get("/").text)
        dup = client.post("/add", data={**GOOD, "name": "hidden inn", "area": "modern market"})
        self.assertEqual(dup.status_code, 400)

    def test_admin_needs_key(self):
        self.assertEqual(client.get("/admin?key=wrong").status_code, 403)
        self.assertEqual(client.get("/admin?key=secret").status_code, 200)

    def test_category_pages(self):
        for s in ["hotels", "food", "attractions", "recreation", "events"]:
            self.assertEqual(client.get(f"/category/{s}").status_code, 200, s)
        self.assertEqual(client.get("/category/bogus").status_code, 404)

    def test_food_page_has_dishes_and_attractions_have_distances(self):
        self.assertIn("Pounded yam", client.get("/category/food").text)
        self.assertIn("Distance from Makurdi", client.get("/category/attractions").text)

    def test_distance_page(self):
        self.assertIn("Drive time", client.get("/distance?a=Makurdi&b=Gboko").text)
        self.assertIn("different towns", client.get("/distance?a=Gboko&b=Gboko").text)
        self.assertIn("choose two towns", client.get("/distance?a=Nowhere&b=Gboko").text)

    def test_distance_math(self):
        self.assertTrue(55 < main.km_between("Makurdi", "Gboko") < 80)
        self.assertAlmostEqual(main.km_between("Makurdi", "Makurdi"), 0, places=3)

    def test_fake_photo_rejected_and_real_png_accepted(self):
        bad = client.post("/add", data={**GOOD, "name": "Photo Bad", "area": "A1"},
                          files={"photo": ("x.jpg", b"not an image", "image/jpeg")})
        self.assertEqual(bad.status_code, 400)
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 30
        ok = client.post("/add", data={**GOOD, "name": "Photo Good", "area": "A2"},
                         files={"photo": ("x.png", png, "image/png")})
        self.assertEqual(ok.status_code, 200)

    def test_address_and_menu(self):
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 30
        bad = client.post("/add", data={**GOOD, "name": "Menu Bad", "area": "B1"},
                          files={"menu": ("m.jpg", b"nope", "image/jpeg")})
        self.assertEqual(bad.status_code, 400)
        ok = client.post("/add", data={**GOOD, "name": "Menu Good", "area": "B2", "address": "12 Test Road"},
                         files={"menu": ("m.png", png, "image/png")})
        self.assertEqual(ok.status_code, 200)
        conn = main.get_conn()
        conn.execute("UPDATE places SET approved=1")
        conn.commit()
        pid = conn.execute("SELECT id FROM places WHERE name='Menu Good'").fetchone()["id"]
        conn.close()
        text = client.get(f"/place/{pid}").text
        self.assertIn("12 Test Road", text)
        self.assertIn("Open in Google Maps", text)
        self.assertIn("Menu / price list", text)

    def test_seed_data_loaded(self):
        hotels = client.get("/category/hotels").text
        self.assertIn("Hallydays Hotel", hotels)
        self.assertIn("Benue Metropolitan Hotel", hotels)
        self.assertIn("City Bay Park", client.get("/category/recreation").text)
        self.assertIn("16 Danel Shinyi Street", client.get("/category/hotels").text)

    def test_photo_checklist_needs_key(self):
        self.assertEqual(client.get("/admin/photos?key=bad").status_code, 403)
        self.assertIn("have a photo", client.get("/admin/photos?key=secret").text)

    def test_slugify(self):
        self.assertEqual(main.slugify("Hallydays Hotel & Resort"), "hallydays-hotel-resort")

    def test_phone_normalizer(self):
        self.assertEqual(main.normalize_phone("+234 803 123 4567"), "08031234567")
        self.assertIsNone(main.normalize_phone("12345"))
        self.assertEqual(main.normalize_phone(""), "")


if __name__ == "__main__":
    unittest.main()
