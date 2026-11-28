from datetime import timedelta

from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.contrib.staticfiles import finders
from django.core.management import call_command
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.core.models import SiteSettings
from apps.events.models import Event


class CorePageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_initial_data", verbosity=0)

    def test_homepage_and_about_return_200(self):
        self.assertEqual(self.client.get(reverse("core:home")).status_code, 200)
        self.assertEqual(self.client.get(reverse("core:about")).status_code, 200)

    def test_public_pages_use_round_tab_logo(self):
        for page in ("core:home", "services:list", "core:programmes_events", "core:partnerships"):
            with self.subTest(page=page):
                response = self.client.get(reverse(page))
                self.assertContains(response, 'rel="icon" type="image/png" href="/static/images/branding/tiih_logo_round.png?v=20261116-1"')

    def test_chair_whatsapp_button_appears_on_public_pages(self):
        for page in ("core:home", "contact:contact"):
            with self.subTest(page=page):
                response = self.client.get(reverse(page))
                self.assertContains(response, 'href="https://wa.me/254722274257"')
                self.assertContains(response, 'aria-label="Chat with Dr. Mwakio Mwagandi, TIIH Chairman, on WhatsApp')

    def test_chair_whatsapp_button_can_be_changed_or_hidden(self):
        site_settings = SiteSettings.objects.get(pk=1)
        site_settings.chair_whatsapp_number = "+254700123456"
        site_settings.save(update_fields=["chair_whatsapp_number"])
        self.assertContains(self.client.get(reverse("core:home")), 'href="https://wa.me/254700123456"')

        site_settings.chair_whatsapp_number = ""
        site_settings.save(update_fields=["chair_whatsapp_number"])
        self.assertNotContains(self.client.get(reverse("core:home")), "https://wa.me/")

    def test_homepage_section_order(self):
        html = self.client.get(reverse("core:home")).content.decode()
        section_ids = ["about-hub", "chair-message", "services", "innovations", "programs", "events"]
        positions = [html.index(f'id="{section_id}"') for section_id in section_ids]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn('id="highlights"', html)

    def test_homepage_requested_content_and_navigation_updates(self):
        html = self.client.get(reverse("core:home")).content.decode()
        self.assertIn("About TIIH", html)
        self.assertIn("Where we cultivate entrepreneurs", html)
        self.assertIn("TIIH is the organ of Taita Taveta University", html)
        self.assertIn("Message from the Chairman", html)
        self.assertIn("Featured Innovations", html)
        self.assertIn("Programmes &amp; Events", html)
        self.assertIn("Partnerships", html)
        self.assertIn("Our Services", html)
        self.assertIn("Dr. Mwakio Mwagandi", html)
        self.assertIn("Upcycled Cotton Hydro-Pellets", html)
        self.assertIn("Blood Bank Management System", html)
        self.assertIn("Blue Bin", html)
        self.assertNotIn("AI-Powered Multilingual Learning Platform", html)
        self.assertLess(html.index("Upcycled Cotton Hydro-Pellets"), html.index("Blood Bank Management System"))
        self.assertLess(html.index("Blood Bank Management System"), html.index("Blue Bin"))
        self.assertIn("images/innovations/blue-bin-pwani-group.jpeg", html)
        self.assertNotIn("images/innovations/blue-bin-pwani-innovation-week.png", html)
        self.assertIn("No upcoming events for now", html)
        self.assertNotIn("Innovation Pitch &amp; Partnership Forum", html)
        self.assertIn('class="section innovation-section" id="innovations"', html)
        self.assertIn('class="section-heading text-center mx-auto"><span class="eyebrow">Innovation showcase', html)
        self.assertIn("Ideas for real-world impact", html)
        self.assertIn("Explore projects and innovators featured by TIIH.", html)
        self.assertNotIn('class="section dark-section" id="innovations"', html)
        self.assertNotIn("Draft event", html)
        self.assertLess(html.index("Blue Bin"), html.index("View all innovations"))
        self.assertNotIn("SolarSmart Irrigation Kit", html)
        self.assertNotIn("EcoBrick Circular Build Lab", html)
        self.assertNotIn("Jirani Market Link", html)
        self.assertNotIn("Temporary non-institutional image", html)
        self.assertNotIn('class="nav-contact', html)
        self.assertNotIn('class="brand" href=', html)

    def test_banner_static_fallback_renders(self):
        response = self.client.get(reverse("core:about"))
        self.assertContains(response, "images/banners/tiih_outreach_about.jpeg")
        self.assertContains(response, "Where Innovation Takes Root")
        self.assertNotContains(response, "TIIH: Where Innovation Takes Root")

        for route in ("core:home", "services:list", "projects:list", "team:list", "contact:contact"):
            with self.subTest(route=route):
                self.assertContains(self.client.get(reverse(route)), "images/banners/tiih_training_hero.png")

    def test_about_foundation_and_values_layout(self):
        html = self.client.get(reverse("core:about")).content.decode()
        self.assertIn("TIIH is the organ of Taita Taveta University", html)
        self.assertIn('class="section pillars-section"', html)
        self.assertEqual(html.count('class="vision-card"'), 3)
        self.assertIn('<span class="eyebrow">Vision</span>', html)
        self.assertIn('<span class="eyebrow">Mission</span>', html)
        self.assertNotIn('<span class="eyebrow">Our vision</span>', html)
        self.assertNotIn('<span class="eyebrow">Our mission</span>', html)
        self.assertEqual(html.count('class="foundation-copy"'), 3)
        self.assertNotIn('<h3>A flourishing society powered by innovation and entrepreneurship</h3>', html)
        self.assertIn('class="section values-section"', html)
        self.assertNotIn('class="section dark-section"', html)

    def test_fixed_content_uses_no_database_tables(self):
        removed_models = ("ChairMessage", "CoreValue", "FocusArea", "Program", "Achievement")
        for model_name in removed_models:
            with self.assertRaises(LookupError):
                apps.get_model("core", model_name)

        table_names = connection.introspection.table_names()
        for table_name in (
            "core_chairmessage",
            "core_corevalue",
            "core_focusarea",
            "core_program",
            "core_achievement",
        ):
            self.assertNotIn(table_name, table_names)
        self.assertFalse(
            ContentType.objects.filter(
                app_label="core",
                model__in=("achievement", "chairmessage", "corevalue", "focusarea", "program"),
            ).exists()
        )

        home = self.client.get(reverse("core:home"))
        about = self.client.get(reverse("core:about"))
        self.assertContains(home, "Dr. Mwakio Mwagandi")
        self.assertContains(home, "Innovation Incubation")
        self.assertContains(about, "Innovativeness")
        self.assertContains(about, "Cross-cutting Areas")

    def test_upcoming_event_is_shown_and_past_event_is_hidden(self):
        Event.objects.create(title="Future approved event", slug="future-event", description="Future", venue="Online", start_datetime=timezone.now() + timedelta(days=3), is_published=True)
        Event.objects.create(title="Past approved event", slug="past-event", description="Past", venue="Online", start_datetime=timezone.now() - timedelta(days=3), is_published=True)
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "Future approved event")
        self.assertNotContains(response, "Past approved event")

    def test_no_upcoming_events_shows_empty_state_not_sample_events(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "No upcoming events for now")
        self.assertContains(response, "Please check back for future TIIH workshops and activities.")
        self.assertNotContains(response, "Innovation Ideation &amp; Design Sprint")
        self.assertNotContains(response, "Startup Readiness &amp; Business Model Clinic")
        self.assertNotContains(response, "Innovation Pitch &amp; Partnership Forum")

    def test_programmes_and_partnerships_pages_use_approved_feedback(self):
        programmes = self.client.get(reverse("core:programmes_events"))
        self.assertContains(programmes, "From Innovation to Impact: SeaVuria STEM Boot Camp")
        self.assertContains(programmes, "24–26 November 2026")
        self.assertContains(programmes, "six student teams")
        self.assertContains(programmes, "Business Model Canvas")
        self.assertContains(programmes, "90-day innovation action plan")
        for image in (
            "seavuria-team-workshop.webp",
            "seavuria-student-prototype.webp",
            "seavuria-student-presentation.webp",
        ):
            self.assertContains(programmes, image)
        self.assertLess(programmes.content.index(b'id="seavuria-bootcamp"'), programmes.content.index(b'id="whitebox-bootcamp"'))
        self.assertContains(programmes, "Huduma Whitebox Entrepreneurship Boot Camp")
        self.assertContains(programmes, "29 September 2026")
        self.assertContains(programmes, "whitebox-bootcamp-facilitator.png")
        self.assertContains(programmes, "whitebox-training-2026-flyer.png")
        self.assertContains(programmes, "Youth Entrepreneurship and Innovation Readiness Pilot")
        self.assertContains(programmes, "African Social Venture Incubation")
        self.assertContains(programmes, "No upcoming events for now")

        partners = self.client.get(reverse("core:partnerships"))
        for name in (
            "Mbeya University of Science and Technology", "Cambridge Centre for Social Innovation",
            "Africa 2100 NFP", "Coast Innovation Hubs Network",
            "Government of Taita Taveta County",
        ):
            self.assertContains(partners, name)
        self.assertContains(partners, "CiHN")
        self.assertContains(partners, "images/partners/mbeya-university-logo.jpg")

    def test_new_programmes_page_shows_only_future_published_events(self):
        Event.objects.create(title="Future programme", slug="future-programme", description="Future", venue="TTU", start_datetime=timezone.now() + timedelta(days=3), is_published=True)
        Event.objects.create(title="Past programme", slug="past-programme", description="Past", venue="TTU", start_datetime=timezone.now() - timedelta(days=3), is_published=True)
        response = self.client.get(reverse("core:programmes_events"))
        self.assertContains(response, "Future programme")
        self.assertNotContains(response, "Past programme")

    def test_required_static_assets_resolve(self):
        for asset in [
            "css/main.css",
            "js/main.js",
            "vendor/bootstrap/bootstrap.min.css",
            "vendor/bootstrap-icons/bootstrap-icons.min.css",
            "vendor/bootstrap-icons/fonts/bootstrap-icons.woff2",
            "vendor/bootstrap-icons/fonts/bootstrap-icons.woff",
            "images/banners/tiih_training_hero.png",
            "images/banners/tiih_outreach_about.jpeg",
            "images/home/tiih_ideas_enterprise.png",
            "images/placeholders/project_default.jpg",
            "images/team/chair_dr_mwakio_mwagandi.jpg",
            "images/team/amina_ndinya.jpeg",
            "images/team/anne_nyabuti.jpeg",
            "images/programmes/whitebox-training-2026-flyer.png",
            "images/programmes/whitebox-bootcamp-facilitator.png",
            "images/programmes/seavuria-team-workshop.webp",
            "images/programmes/seavuria-student-prototype.webp",
            "images/programmes/seavuria-student-presentation.webp",
            "images/partners/mbeya-university-logo.jpg",
            "images/partners/cambridge-judge-logo.png",
            "images/partners/africa-2100-logo.png",
            "images/partners/taita-taveta-county-logo.png",
            "images/icons/whatsapp.svg",
            "images/branding/tiih_logo.png",
            "images/branding/tiih_logo_round.png",
            "images/innovations/upcycled-cotton-hydro-pellets.png",
            "images/innovations/blood-bank-presidential-pitch.jpeg",
            "images/innovations/multilingual-learning-platform.svg",
            "images/innovations/blue-bin-pwani-innovation-week.png",
            "images/innovations/blue-bin-pwani-group.jpeg",
        ]:
            self.assertIsNotNone(finders.find(asset), asset)

    def test_robots_and_sitemap_load(self):
        self.assertEqual(self.client.get(reverse("core:robots")).status_code, 200)
        sitemap = self.client.get("/sitemap.xml")
        self.assertEqual(sitemap.status_code, 200)
        self.assertContains(sitemap, "/programmes-events/")
        self.assertContains(sitemap, "/partnerships/")
