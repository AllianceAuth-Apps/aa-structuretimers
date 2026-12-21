import datetime as dt
from unittest.mock import Mock, patch

from django.test import override_settings

from app_utils.testing import NoSocketsTestCase

from structuretimers.constants import EveTypeId
from structuretimers.forms import TimerForm
from structuretimers.models import Timer
from structuretimers.tests.testdata.factory import (
    CitadelTypeFactory,
    EveSolarSystemLowSecFactory,
    RefineryTypeFactory,
    SkyhookTypeFactory,
    UserWithAccessFactory,
)

FORMS_PATH = "structuretimers.forms"
MODELS_PATH = "structuretimers.models"


def create_form_data(**kwargs):
    form_data = {
        "eve_solar_system_2": 30004984,
        "structure_type_2": EveTypeId.ASTRAHUS.value,
        "timer_type": Timer.Type.NONE,
        "objective": Timer.Objective.UNDEFINED,
        "visibility": Timer.Visibility.UNRESTRICTED,
    }
    if kwargs:
        form_data.update(kwargs)
    return form_data


class TestTimerFormIsValid(NoSocketsTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.system_abune = EveSolarSystemLowSecFactory(id=30004984, name="Abune")
        cls.type_astrahus = CitadelTypeFactory(id=35832, name="Astrahus")
        cls.type_athanor = RefineryTypeFactory(id=35835, name="Athanor")
        SkyhookTypeFactory()

    def test_should_accept_normal_timer_with_date_parts(self):
        # given
        form_data = create_form_data(days_left=0, hours_left=3, minutes_left=30)
        form = TimerForm(data=form_data)
        # when / then
        self.assertTrue(form.is_valid())

    def test_should_accept_normal_timer_with_date(self):
        # given
        form_data = create_form_data(date="2022-03-05 20:07")
        form = TimerForm(data=form_data)
        # when / then
        self.assertTrue(form.is_valid())

    def test_should_accept_normal_timer_with_partial_date_1(self):
        # given
        form_data = create_form_data(days_left=1)
        form = TimerForm(data=form_data)
        # when / then
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["timer_type"], Timer.Type.NONE)

    def test_should_accept_normal_timer_with_partial_date_2(self):
        # given
        form_data = create_form_data(hours_left=1)
        form = TimerForm(data=form_data)
        # when / then
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["timer_type"], Timer.Type.NONE)

    def test_should_accept_normal_timer_with_partial_date_3(self):
        # given
        form_data = create_form_data(minutes_left=1)
        form = TimerForm(data=form_data)
        # when / then
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["timer_type"], Timer.Type.NONE)

    def test_should_accept_preliminary_timer_without_date(self):
        # given
        form_data = create_form_data(timer_type=Timer.Type.PRELIMINARY)
        form = TimerForm(data=form_data)
        # when / then
        self.assertTrue(form.is_valid())

    def test_should_upgrade_preliminary_timer_when_date_parts_specified(self):
        # given
        form_data = create_form_data(
            timer_type=Timer.Type.PRELIMINARY,
            days_left=0,
            hours_left=3,
            minutes_left=30,
        )
        form = TimerForm(data=form_data)
        # when / then
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["timer_type"], Timer.Type.NONE)
        self.assertIsNone(form.cleaned_data["date"])
        self.assertIsNotNone(form.cleaned_data["days_left"])
        self.assertIsNotNone(form.cleaned_data["hours_left"])
        self.assertIsNotNone(form.cleaned_data["minutes_left"])

    def test_should_upgrade_preliminary_timer_when_date_parts_specified_2(self):
        # given
        form_data = create_form_data(timer_type=Timer.Type.PRELIMINARY, days_left=5)
        form = TimerForm(data=form_data)
        # when / then
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["timer_type"], Timer.Type.NONE)
        self.assertIsNone(form.cleaned_data["date"])
        self.assertIsNotNone(form.cleaned_data["days_left"])
        self.assertIsNotNone(form.cleaned_data["hours_left"])
        self.assertIsNotNone(form.cleaned_data["minutes_left"])

    def test_should_upgrade_preliminary_timer_when_date_specified(self):
        # given
        form_data = create_form_data(
            timer_type=Timer.Type.PRELIMINARY, date="2022-03-05 20:07"
        )
        form = TimerForm(data=form_data)
        # when / then
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["timer_type"], Timer.Type.NONE)
        self.assertIsNone(form.cleaned_data["days_left"])
        self.assertIsNone(form.cleaned_data["hours_left"])
        self.assertIsNone(form.cleaned_data["minutes_left"])
        self.assertIsNotNone(form.cleaned_data["date"])

    def test_should_set_timer_as_preliminary_timer_when_no_date_specified(self):
        # given
        form_data = create_form_data(timer_type=Timer.Type.ARMOR)
        form = TimerForm(data=form_data)
        # when / then
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["timer_type"], Timer.Type.PRELIMINARY)
        self.assertIsNone(form.cleaned_data["date"])
        self.assertIsNone(form.cleaned_data["days_left"])
        self.assertIsNone(form.cleaned_data["hours_left"])
        self.assertIsNone(form.cleaned_data["minutes_left"])

    def test_should_not_accept_timer_without_solar_system(self):
        # given
        form_data = create_form_data(days_left=0, hours_left=3, minutes_left=30)
        del form_data["eve_solar_system_2"]
        form = TimerForm(data=form_data)
        # when / then
        self.assertFalse(form.is_valid())

    def test_should_not_accept_timer_without_structure_type(self):
        # given
        form_data = create_form_data(days_left=0, hours_left=3, minutes_left=30)
        del form_data["structure_type_2"]
        form = TimerForm(data=form_data)
        # when / then
        self.assertFalse(form.is_valid())

    def test_should_not_accept_invalid_days(self):
        # given
        form_data = create_form_data(days_left=-1, hours_left=3, minutes_left=30)
        form = TimerForm(data=form_data)
        # when / then
        self.assertFalse(form.is_valid())

    def test_should_not_accept_invalid_date(self):
        # given
        form_data = create_form_data(date="2022.31.05 20:07:59")
        form = TimerForm(data=form_data)
        # when / then
        self.assertFalse(form.is_valid())

    def test_should_not_accept_moon_mining_type_for_non_mining_structures(self):
        # given
        form_data = create_form_data(
            timer_type=Timer.Type.MOONMINING,
            structure_type_2=self.type_astrahus.id,
            days_left=0,
            hours_left=3,
            minutes_left=30,
        )
        form = TimerForm(data=form_data)
        # when / then
        self.assertFalse(form.is_valid())

    @patch("requests.get")
    def test_should_accept_details_image_url_without_loading_it(self, mock_get):
        # given
        form_data = create_form_data(
            days_left=0,
            hours_left=3,
            minutes_left=30,
            details_image_url="https://i.imgur.com/mcypNRg.png",
        )
        form = TimerForm(data=form_data)
        # when
        result = form.is_valid()
        # then
        self.assertTrue(result)
        mock_get.assert_not_called()

    @patch("requests.get")
    def test_should_not_allow_invalid_details_image_url(self, mock_get):
        cases = [
            ("no url", "invalid-url"),
            ("ftp scheme", "ftp://www.example.com/image.png"),
        ]
        for name, url in cases:
            with self.subTest(name=name):
                # given
                form_data = create_form_data(
                    days_left=0,
                    hours_left=3,
                    minutes_left=30,
                    details_image_url=url,
                )
                form = TimerForm(data=form_data)
                # when
                result = form.is_valid()
                # then
                self.assertFalse(result)
                self.assertEqual(
                    form.errors["details_image_url"], ["Enter a valid URL."]
                )

    @override_settings(SITE_URL="https://auth.example.com")
    def test_should_not_allow_details_image_url_on_this_site(self):
        cases = [
            ("site host", "https://auth.example.com/groups/", False),
            (
                "site host other case and port",
                "http://AUTH.example.com:8080/a.png",
                False,
            ),
            ("other subdomain", "https://forum.example.com/a.png", True),
            ("other site", "https://i.imgur.com/a.png", True),
        ]
        for name, url, want in cases:
            with self.subTest(name=name):
                # given
                form_data = create_form_data(
                    days_left=0,
                    hours_left=3,
                    minutes_left=30,
                    details_image_url=url,
                )
                form = TimerForm(data=form_data)
                # when
                result = form.is_valid()
                # then
                self.assertEqual(result, want)
                if not want:
                    self.assertEqual(
                        form.errors["details_image_url"],
                        ["Images from this site can not be used."],
                    )

    def test_should_allow_theft_timer_for_skyhook_only(self):
        cases = [
            ("skyhook", EveTypeId.ORBITAL_SKYHOOK.value, True),
            ("citadel", EveTypeId.ASTRAHUS.value, False),
            ("poco", EveTypeId.CUSTOMS_OFFICE.value, False),
            ("ihub", EveTypeId.IHUB.value, False),
            ("tcu", EveTypeId.TCU.value, False),
        ]
        for tc in cases:
            with self.subTest(name=tc[0]):
                form_data = create_form_data(
                    days_left=0,
                    hours_left=3,
                    minutes_left=30,
                    timer_type=Timer.Type.THEFT,
                    structure_type_2=tc[1],
                )
                form = TimerForm(data=form_data)
                self.assertIs(form.is_valid(), tc[2], form.errors)


@patch(MODELS_PATH + "._task_calc_timer_distances_for_all_staging_systems", Mock())
@patch(MODELS_PATH + "._task_schedule_notifications_for_timer", Mock())
class TestTimerFormSave(NoSocketsTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = UserWithAccessFactory()
        cls.system_abune = EveSolarSystemLowSecFactory(id=30004984, name="Abune")
        cls.type_astrahus = CitadelTypeFactory(id=35832, name="Astrahus")
        cls.type_athanor = RefineryTypeFactory(id=35835, name="Athanor")
        SkyhookTypeFactory()

    def test_should_create_new_normal_timer(self):
        # given
        form_data = create_form_data(
            days_left=0, hours_left=3, minutes_left=30, timer_type=Timer.Type.ARMOR
        )
        form = TimerForm(user=self.user, data=form_data)
        # when
        form.save()
        # then
        timer = Timer.objects.first()
        self.assertEqual(timer.timer_type, Timer.Type.ARMOR)
        self.assertIsNotNone(timer.date)

    def test_should_save_date_without_seconds_when_created_with_time_left(self):
        # given
        form_data = create_form_data(hours_left=1)
        form = TimerForm(user=self.user, data=form_data)
        current_time = dt.datetime(2026, 12, 20, 8, 47, 45, 611, tzinfo=dt.timezone.utc)
        # when
        with patch(FORMS_PATH + ".now", return_value=current_time):
            form.save()
        # then
        timer = Timer.objects.first()
        self.assertEqual(
            timer.date, dt.datetime(2026, 12, 20, 9, 47, tzinfo=dt.timezone.utc)
        )

    def test_should_create_new_preliminary_timer(self):
        # given
        form_data = create_form_data()
        form = TimerForm(user=self.user, data=form_data)
        # when
        form.save()
        # then
        timer = Timer.objects.first()
        self.assertEqual(timer.timer_type, Timer.Type.PRELIMINARY)
        self.assertIsNone(timer.date)

    def test_should_promote_preliminary_timer_to_normal_timer(self):
        # given
        form_data = create_form_data(timer_type=Timer.Type.PRELIMINARY, days_left=1)
        form = TimerForm(user=self.user, data=form_data)
        # when
        form.save()
        # then
        timer = Timer.objects.first()
        self.assertEqual(timer.timer_type, Timer.Type.NONE)
        self.assertIsNotNone(timer.date)
