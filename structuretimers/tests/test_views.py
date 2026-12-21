import datetime as dt
import re
from http import HTTPStatus
from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.contrib.messages import get_messages
from django.db import connection
from django.http import HttpResponse
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils.timezone import now

from app_utils.testdata_factories import (
    EveAllianceInfoFactory,
    EveCharacterFactory,
    EveCorporationInfoFactory,
)
from app_utils.testing import (
    NoSocketsTestCase,
    json_response_to_dict,
    json_response_to_python,
)

from structuretimers.models import Timer
from structuretimers.tests.testdata.factory import (
    CitadelTypeFactory,
    DistancesFromStagingFactory,
    EveSolarSystemFactory,
    StagingSystemFactory,
    TimerFactory,
    UserMainFactory,
    UserWithAccessFactory,
    UserWithCreateFactory,
    UserWithManageFactory,
)

MODELS_PATH = "structuretimers.models"


class TestViewBase(NoSocketsTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_1 = UserWithAccessFactory()
        cls.user_2 = UserWithManageFactory()
        cls.user_3 = UserWithAccessFactory()

        cls.timer_1 = TimerFactory(
            structure_name="Timer 1",
            location_details="Near the star",
            date=now() + dt.timedelta(hours=4),
            eve_character=cls.character_1,
            eve_corporation=cls.corporation_1,
            user=cls.user_1,
            eve_solar_system=cls.system_abune,
            structure_type=cls.type_astrahus,
            owner_name="Big Boss",
            details_image_url="http://www.example.com/dummy.png",
            details_notes="Some notes",
        )
        cls.timer_2 = TimerFactory(
            structure_name="Timer 2",
            date=now() - dt.timedelta(hours=8),
            eve_character=cls.character_1,
            eve_corporation=cls.corporation_1,
            user=cls.user_1,
            eve_solar_system=cls.system_abune,
            structure_type=cls.type_raitaru,
            is_important=True,
        )
        cls.timer_3 = TimerFactory(
            structure_name="Timer 3",
            date=now() - dt.timedelta(hours=8),
            eve_character=cls.character_1,
            eve_corporation=cls.corporation_1,
            user=cls.user_1,
            eve_solar_system=cls.system_enaluri,
            structure_type=cls.type_astrahus,
        )
        cls.timer_4 = TimerFactory(
            timer_type=Timer.Type.PRELIMINARY,
            structure_name="Timer 4",
            eve_character=cls.character_1,
            eve_corporation=cls.corporation_1,
            user=cls.user_1,
        )


class TestTimerList_SelectedStagingSystem(NoSocketsTestCase):
    def test_should_open_with_main_staging_system(self):
        # given
        StagingSystemFactory()
        staging_system = StagingSystemFactory(is_main=True)
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get("/structuretimers/")

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(
            response.context_data["selected_staging_system"], staging_system
        )

    def test_should_open_with_first_staging_system_when_there_is_no_main(self):
        # given
        staging_system = StagingSystemFactory()
        StagingSystemFactory()
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get("/structuretimers/")

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(
            response.context_data["selected_staging_system"], staging_system
        )

    def test_should_open_without_staging_system(self):
        # given
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get("/structuretimers/")

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertIsNone(response.context_data["selected_staging_system"])

    def test_should_ignore_wrong_staging_system_name(self):
        # given
        staging_system = StagingSystemFactory(is_main=True)
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get("/structuretimers/?staging=invalid_name")

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(
            response.context_data["selected_staging_system"], staging_system
        )

    def test_should_handle_multiple_invalid_staging_systems(self):
        # given
        StagingSystemFactory(eve_solar_system=None)
        StagingSystemFactory(eve_solar_system=None)
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get("/structuretimers/")

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertIsNone(response.context_data["selected_staging_system"])

    def test_should_handle_multiple_invalid_staging_systems_with_main(self):
        # given
        StagingSystemFactory(eve_solar_system=None, is_main=True)
        StagingSystemFactory(eve_solar_system=None)
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get("/structuretimers/")

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertIsNone(response.context_data["selected_staging_system"])


def json_response_pks(response: HttpResponse) -> set[int]:
    return set(json_response_to_dict(response).keys())


class TestTimerListData(NoSocketsTestCase):
    view_name = "structuretimers:timer_list_data"

    def _get_timer_list_data(self, tab_name: str = "current", user: User | None = None):
        if not user:
            user = self.user_1
        self.client.force_login(user)
        return self.client.get(
            reverse("structuretimers:timer_list_data", args=[tab_name])
        )

    def _get_timer_list_data_ids(
        self, tab_name: str = "current", user: User | None = None
    ) -> set:
        response = self._get_timer_list_data(tab_name, user)
        self.assertEqual(response.status_code, HTTPStatus.OK)
        return set(json_response_to_dict(response).keys())

    # def test_timer_list_view_loads(self):
    #     request = self.factory.get(reverse("structuretimers:timer_list"))
    #     request.user = self.user_1
    #     response = views.timer_list(request)
    #     self.assertEqual(response.status_code, HTTPStatus.OK)

    def test_should_return_current_timers(self):
        # given
        timer = TimerFactory()
        TimerFactory(date=now() - dt.timedelta(hours=8))
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get(reverse(self.view_name, args=["current"]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertSetEqual(json_response_pks(response), {timer.id})

    def test_should_return_past_timers(self):
        # given
        TimerFactory()
        timer = TimerFactory(date=now() - dt.timedelta(hours=8))
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get(reverse(self.view_name, args=["past"]))

        # then
        self.assertSetEqual(json_response_pks(response), {timer.id})

    def test_should_return_preliminary_timers(self):
        # given
        TimerFactory()
        timer = TimerFactory(timer_type=Timer.Type.PRELIMINARY)
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get(reverse(self.view_name, args=["preliminary"]))

        # then
        self.assertSetEqual(json_response_pks(response), {timer.id})

    def test_should_not_need_more_queries_for_more_timers(self):
        # given
        staging_system = StagingSystemFactory()
        url = reverse(self.view_name, args=["current"])
        data = {"staging": staging_system.pk}
        self.client.force_login(UserWithAccessFactory())
        DistancesFromStagingFactory(timer=TimerFactory(), staging_system=staging_system)
        with CaptureQueriesContext(connection) as queries_one_timer:
            self.client.get(url, data=data)
        for _ in range(3):
            DistancesFromStagingFactory(
                timer=TimerFactory(), staging_system=staging_system
            )

        # when
        with CaptureQueriesContext(connection) as queries_many_timers:
            response = self.client.get(url, data=data)

        # then
        self.assertEqual(len(json_response_pks(response)), 4)
        self.assertEqual(len(queries_many_timers), len(queries_one_timer))

    def test_should_return_timers_without_solar_system(self):
        # given
        timer_1 = TimerFactory(eve_solar_system=None, location_details="Near the star")
        timer_2 = TimerFactory()
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get(reverse(self.view_name, args=["current"]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertSetEqual(json_response_pks(response), {timer_1.id, timer_2.id})
        obj = json_response_to_dict(response)[timer_1.id]
        self.assertEqual(obj["location"], "(unknown)<br><em>Near the star</em>")
        self.assertEqual(obj["system_name"], "")
        self.assertEqual(obj["region_name"], "")

    def test_should_escape_names_as_they_are_inserted_into_the_page_as_html(self):
        # given
        name = '"><img src=x onerror="alert(1)">'
        user = UserWithAccessFactory()
        corporation = user.profile.main_character.corporation
        corporation.corporation_name = name
        corporation.save()
        solar_system = EveSolarSystemFactory(
            name=name, eve_constellation__eve_region__name=name
        )
        timer = TimerFactory(
            eve_corporation=corporation,
            eve_solar_system=solar_system,
            owner_name=name,
            structure_type=CitadelTypeFactory(name=name),
            visibility=Timer.Visibility.CORPORATION,
        )
        self.client.force_login(user)

        # when
        response = self.client.get(reverse(self.view_name, args=["current"]))

        # then
        obj = json_response_to_dict(response)[timer.id]
        for column in (
            "owner_name",
            "region_name",
            "structure_type_name",
            "system_name",
            "visibility",
        ):
            with self.subTest(column=column):
                self.assertEqual(
                    obj[column],
                    "&quot;&gt;&lt;img src=x onerror=&quot;alert(1)&quot;&gt;",
                )

    def test_should_not_give_access_without_basic_permission(self):
        # given
        TimerFactory()
        self.client.force_login(UserMainFactory())

        # when
        response = self.client.get(reverse(self.view_name, args=["current"]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.FORBIDDEN)

    def test_should_return_corp_restricted_for_corp_member_only(self):
        # given
        user = UserWithAccessFactory()
        ec = EveCorporationInfoFactory(
            corporation_id=user.profile.main_character.corporation_id
        )
        timer = TimerFactory(
            visibility=Timer.Visibility.CORPORATION, eve_corporation=ec
        )
        TimerFactory(visibility=Timer.Visibility.CORPORATION)
        self.client.force_login(user)

        # when
        response = self.client.get(reverse(self.view_name, args=["current"]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertSetEqual(json_response_pks(response), {timer.id})

    def test_show_alliance_restricted_to_alliance_member(self):
        # given
        corp = EveCorporationInfoFactory(create_alliance=True)
        ec = EveCharacterFactory(
            corporation_id=corp.corporation_id, alliance_id=corp.alliance.alliance_id
        )
        user = UserWithAccessFactory(main_character__character=ec)
        timer = TimerFactory(
            visibility=Timer.Visibility.ALLIANCE, eve_alliance=corp.alliance
        )
        TimerFactory(visibility=Timer.Visibility.ALLIANCE)
        self.client.force_login(user)

        # when
        response = self.client.get(reverse(self.view_name, args=["current"]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertSetEqual(json_response_pks(response), {timer.id})

    def test_should_show_opsec_restricted__when_user_has_opsec_permission(self):
        # given
        user = UserMainFactory(
            permissions__=[
                "structuretimers.basic_access",
                "structuretimers.opsec_access",
            ]
        )
        timer = TimerFactory(is_opsec=True)
        self.client.force_login(user)

        # when
        response = self.client.get(reverse(self.view_name, args=["current"]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertSetEqual(json_response_pks(response), {timer.id})

    def test_should_not_show_opsec_restricted__when_user_not_has_opsec_permission(self):
        # given
        user = UserMainFactory(
            permissions__=[
                "structuretimers.basic_access",
            ]
        )
        TimerFactory(is_opsec=True)
        self.client.force_login(user)

        # when
        response = self.client.get(reverse(self.view_name, args=["current"]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertSetEqual(json_response_pks(response), set())

    def test_should_return_corp_timer_to_creator_when_in_different_corp(self):
        # given
        user = UserWithAccessFactory()
        timer = TimerFactory(
            visibility=Timer.Visibility.CORPORATION,
            eve_corporation=EveCorporationInfoFactory(),
            user=user,
        )
        self.client.force_login(user)

        # when
        response = self.client.get(reverse(self.view_name, args=["current"]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertSetEqual(json_response_pks(response), {timer.id})

    def test_should_return_corp_timer_to_creator_when_in_different_alliance(self):
        # given
        user = UserWithAccessFactory()
        timer = TimerFactory(
            visibility=Timer.Visibility.ALLIANCE,
            eve_alliance=EveAllianceInfoFactory(),
            user=user,
        )
        self.client.force_login(user)

        # when
        response = self.client.get(reverse(self.view_name, args=["current"]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertSetEqual(json_response_pks(response), {timer.id})

    def test_should_include_distances_1(self):
        # given
        timer = TimerFactory()
        distances = DistancesFromStagingFactory(timer=timer, light_years=1.2, jumps=3)
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get(
            reverse(self.view_name, args=["current"])
            + f"?staging={distances.staging_system.pk}"
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = json_response_to_dict(response)
        obj = data[timer.id]
        self.assertEqual(obj["distance_light_years"], 1.2)
        self.assertEqual(obj["distance_jumps"], 3)
        self.assertTrue(obj["distance"])


def menu_entries(actions_html: str) -> list[str]:
    """Return the entries of an actions menu in order, with "---" for a divider."""
    entries = re.findall(
        r'<i class="[^"]*"></i>([^<]+)</(?:a|button)>|(dropdown-divider)', actions_html
    )
    return [text if text else "---" for text, _ in entries]


class TestTimerListDataActions(NoSocketsTestCase):
    def _get_actions(self, timer: Timer, user: User) -> str:
        self.client.force_login(user)
        response = self.client.get(
            reverse("structuretimers:timer_list_data", args=["current"])
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        return json_response_to_dict(response)[timer.id]["actions"]

    def test_should_show_only_details_button_without_permissions(self):
        # given
        timer = TimerFactory(details_notes="Some notes")
        user = UserWithAccessFactory()

        # when
        actions = self._get_actions(timer, user)

        # then
        self.assertIn(f'data-timerpk="{timer.pk}"', actions)
        self.assertNotIn("invisible", actions)
        self.assertNotIn('data-bs-toggle="dropdown"', actions)

    def test_should_hide_details_button_for_timer_without_details(self):
        # given
        timer = TimerFactory(details_image_url="", details_notes="")
        user = UserWithAccessFactory()

        # when
        actions = self._get_actions(timer, user)

        # then
        self.assertIn("invisible", actions)
        self.assertNotIn("data-timerpk", actions)

    def test_should_show_only_copy_for_timer_of_other_user(self):
        # given
        timer = TimerFactory()
        user = UserWithCreateFactory()

        # when
        actions = self._get_actions(timer, user)

        # then
        self.assertIn("fa-search-plus", actions)
        self.assertEqual(menu_entries(actions), ["Copy"])
        self.assertIn(reverse("structuretimers:copy", args=[timer.pk]), actions)

    def test_should_show_all_actions_for_own_timer(self):
        # given
        user = UserWithCreateFactory()
        timer = TimerFactory(user=user)

        # when
        actions = self._get_actions(timer, user)

        # then
        self.assertEqual(menu_entries(actions), ["Edit", "Copy", "---", "Delete"])
        self.assertIn(reverse("structuretimers:edit", args=[timer.pk]), actions)
        delete_url = reverse("structuretimers:delete", args=[timer.pk])
        self.assertIn('data-bs-target="#modalDeleteTimer"', actions)
        self.assertIn(f'data-url="{delete_url}"', actions)
        self.assertIn(f'data-name="{timer}"', actions)
        self.assertNotIn(f'href="{delete_url}"', actions)
        self.assertIn('"strategy":"fixed"', actions)  # not clipped by the table

    def test_should_show_edit_and_delete_for_manager_without_create(self):
        # given
        timer = TimerFactory()
        user = UserWithManageFactory()

        # when
        actions = self._get_actions(timer, user)

        # then
        self.assertEqual(menu_entries(actions), ["Edit", "---", "Delete"])

    def test_should_escape_timer_name_for_delete_modal(self):
        # given
        user = UserWithCreateFactory()
        timer = TimerFactory(user=user, structure_name='<b>"Evil"</b>')

        # when
        actions = self._get_actions(timer, user)

        # then
        self.assertNotIn("<b>", actions)
        self.assertIn("&lt;b&gt;&quot;Evil&quot;&lt;/b&gt;", actions)


class TestDetailView(NoSocketsTestCase):
    view_name = "structuretimers:detail"

    def test_should_show_normal_timer(self):
        # given
        timer = TimerFactory(structure_name="Alpha")
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get(reverse(self.view_name, args=[timer.pk]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTemplateUsed(response, "structuretimers/timer_detail.html")
        self.assertIn("Alpha", response.rendered_content)

    def test_should_show_preliminary_timer(self):
        # given
        timer = TimerFactory(structure_name="Alpha", timer_type=Timer.Type.PRELIMINARY)
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get(reverse(self.view_name, args=[timer.pk]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTemplateUsed(response, "structuretimers/timer_detail.html")
        self.assertIn("Alpha", response.rendered_content)

    def test_should_not_show_details_when_no_access(self):
        # given
        timer = TimerFactory(structure_name="Alpha", is_opsec=True)
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get(reverse("structuretimers:detail", args=[timer.pk]))
        # then
        self.assertEqual(response.status_code, HTTPStatus.NOT_FOUND)


class TestSelect2Views_SolarSystems(NoSocketsTestCase):
    view_name = "structuretimers:select2_solar_systems"

    def test_should_return_solar_systems(self):
        # given
        EveSolarSystemFactory(id=30004984, name="Abune")
        EveSolarSystemFactory()
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get(reverse(self.view_name), data={"term": "abu"})

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = json_response_to_python(response)
        self.assertEqual(data, {"results": [{"id": 30004984, "text": "Abune"}]})

    def test_should_return_empty_solar_system_list(self):
        # given
        EveSolarSystemFactory(id=30004984, name="Abune")
        EveSolarSystemFactory()
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get(reverse(self.view_name))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = json_response_to_python(response)
        self.assertEqual(data, {"results": None})


class TestEditRemoveTimerView(NoSocketsTestCase):
    def _edit_form_data(self, timer: Timer) -> dict:
        return {
            "eve_solar_system_2": str(timer.eve_solar_system_id),
            "structure_type_2": str(timer.structure_type_id),
            "timer_type": Timer.Type.ARMOR,
            "objective": Timer.Objective.UNDEFINED,
            "visibility": Timer.Visibility.UNRESTRICTED,
            "date": timer.date.strftime("%Y-%m-%d %H:%M"),
            "structure_name": "Hacked Name",
        }

    def test_should_show_edit_form_for_timer_without_solar_system(self):
        # given
        timer = TimerFactory(structure_name="Alpha", eve_solar_system=None)
        self.client.force_login(UserWithManageFactory())

        # when
        response = self.client.get(reverse("structuretimers:edit", args=[timer.pk]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertContains(response, "Alpha")

    def test_should_not_allow_unauthorized_user_to_delete_timer(self):
        # given
        timer = TimerFactory()
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.post(reverse("structuretimers:delete", args=[timer.pk]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.FORBIDDEN)
        self.assertTrue(Timer.objects.filter(pk=timer.pk).exists())

    def test_should_not_allow_unauthorized_user_to_edit_timer(self):
        # given
        timer = TimerFactory(structure_name="Original Name")
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.post(
            reverse("structuretimers:edit", args=[timer.pk]),
            data=self._edit_form_data(timer),
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.FORBIDDEN)
        timer.refresh_from_db()
        self.assertEqual(timer.structure_name, "Original Name")

    def test_should_allow_manager_to_delete_any_timer(self):
        # given
        timer = TimerFactory()
        timer_name = str(timer)
        self.client.force_login(UserWithManageFactory())

        # when
        response = self.client.post(reverse("structuretimers:delete", args=[timer.pk]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.assertEqual(response.url, reverse("structuretimers:timer_list"))
        self.assertFalse(Timer.objects.filter(pk=timer.pk).exists())
        messages = [str(m) for m in get_messages(response.wsgi_request)]
        self.assertEqual(messages, [f"Deleted {timer_name}."])

    def test_should_not_delete_timer_on_get(self):
        # given
        timer = TimerFactory()
        self.client.force_login(UserWithManageFactory())

        # when
        response = self.client.get(reverse("structuretimers:delete", args=[timer.pk]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.METHOD_NOT_ALLOWED)
        self.assertTrue(Timer.objects.filter(pk=timer.pk).exists())

    @patch(
        "structuretimers.models._task_calc_timer_distances_for_all_staging_systems",
        Mock(),
    )
    @patch("structuretimers.models._task_schedule_notifications_for_timer", Mock())
    def test_should_allow_creator_to_edit_own_timer(self):
        # given
        user = UserWithCreateFactory()
        timer = TimerFactory(user=user, structure_name="Original Name")
        self.client.force_login(user)

        # when
        response = self.client.post(
            reverse("structuretimers:edit", args=[timer.pk]),
            data=self._edit_form_data(timer),
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        timer.refresh_from_db()
        self.assertEqual(timer.structure_name, "Hacked Name")

    @patch(
        "structuretimers.models._task_calc_timer_distances_for_all_staging_systems",
        Mock(),
    )
    @patch("structuretimers.models._task_schedule_notifications_for_timer", Mock())
    def test_should_keep_owner_when_manager_edits_timer(self):
        # given
        owner = UserWithCreateFactory()
        owner_character = owner.profile.main_character
        timer = TimerFactory(
            user=owner,
            eve_character=owner_character,
            eve_corporation=owner_character.corporation,
            eve_alliance=owner_character.alliance,
        )
        self.client.force_login(UserWithManageFactory())

        # when
        response = self.client.post(
            reverse("structuretimers:edit", args=[timer.pk]),
            data=self._edit_form_data(timer),
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        timer.refresh_from_db()
        self.assertEqual(timer.structure_name, "Hacked Name")
        self.assertEqual(timer.user, owner)
        self.assertEqual(timer.eve_character, owner_character)
        self.assertEqual(timer.eve_corporation, owner_character.corporation)
        self.assertEqual(timer.eve_alliance, owner_character.alliance)


class TestCopyTimerView(NoSocketsTestCase):
    view_name = "structuretimers:copy"

    def _copy_form_data(self, timer: Timer) -> dict:
        return {
            "eve_solar_system_2": str(timer.eve_solar_system_id),
            "structure_type_2": str(timer.structure_type_id),
            "timer_type": Timer.Type.ARMOR,
            "objective": Timer.Objective.UNDEFINED,
            "visibility": Timer.Visibility.UNRESTRICTED,
            "days_left": 1,
            "hours_left": 2,
            "minutes_left": 3,
        }

    def test_should_show_copy_form_for_visible_timer(self):
        # given
        timer = TimerFactory(structure_name="Alpha")
        self.client.force_login(UserWithCreateFactory())

        # when
        response = self.client.get(reverse(self.view_name, args=[timer.pk]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertContains(response, "Alpha")

    def test_should_show_copy_form_for_timer_without_solar_system(self):
        # given
        timer = TimerFactory(structure_name="Alpha", eve_solar_system=None)
        self.client.force_login(UserWithCreateFactory())

        # when
        response = self.client.get(reverse(self.view_name, args=[timer.pk]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertContains(response, "Alpha")

    def test_should_not_show_opsec_timer_without_opsec_access(self):
        # given
        timer = TimerFactory(is_opsec=True)
        self.client.force_login(UserWithCreateFactory())

        # when
        response = self.client.get(reverse(self.view_name, args=[timer.pk]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.NOT_FOUND)

    def test_should_not_show_timer_restricted_to_other_corporation(self):
        # given
        timer = TimerFactory(
            visibility=Timer.Visibility.CORPORATION,
            eve_corporation=EveCorporationInfoFactory(),
        )
        self.client.force_login(UserWithCreateFactory())

        # when
        response = self.client.get(reverse(self.view_name, args=[timer.pk]))

        # then
        self.assertEqual(response.status_code, HTTPStatus.NOT_FOUND)

    @patch(
        "structuretimers.models._task_calc_timer_distances_for_all_staging_systems",
        Mock(),
    )
    @patch("structuretimers.models._task_schedule_notifications_for_timer", Mock())
    def test_should_not_copy_opsec_timer_without_opsec_access(self):
        # given
        timer = TimerFactory(is_opsec=True)
        self.client.force_login(UserWithCreateFactory())

        # when
        response = self.client.post(
            reverse(self.view_name, args=[timer.pk]), data=self._copy_form_data(timer)
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.NOT_FOUND)
        self.assertEqual(Timer.objects.count(), 1)

    @patch(
        "structuretimers.models._task_calc_timer_distances_for_all_staging_systems",
        Mock(),
    )
    @patch("structuretimers.models._task_schedule_notifications_for_timer", Mock())
    def test_should_make_copier_the_owner_of_the_copy(self):
        # given
        owner = UserWithCreateFactory()
        owner_character = owner.profile.main_character
        timer = TimerFactory(
            user=owner,
            eve_character=owner_character,
            eve_corporation=owner_character.corporation,
            eve_alliance=owner_character.alliance,
        )
        copier = UserWithCreateFactory()
        self.client.force_login(copier)

        # when
        response = self.client.post(
            reverse(self.view_name, args=[timer.pk]), data=self._copy_form_data(timer)
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        copy = Timer.objects.exclude(pk=timer.pk).get()
        copier_character = copier.profile.main_character
        self.assertEqual(copy.user, copier)
        self.assertEqual(copy.eve_character, copier_character)
        self.assertEqual(copy.eve_corporation, copier_character.corporation)
        self.assertEqual(copy.eve_alliance, copier_character.alliance)
        timer.refresh_from_db()
        self.assertEqual(timer.user, owner)
        self.assertEqual(timer.eve_character, owner_character)
        self.assertEqual(timer.eve_corporation, owner_character.corporation)
        self.assertEqual(timer.eve_alliance, owner_character.alliance)


class TestPageTitles(NoSocketsTestCase):
    """Each page shows its title in the page header and in the browser tab."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user = UserWithCreateFactory()
        cls.timer = TimerFactory(user=cls.user)

    def assertPageTitle(self, response: HttpResponse, title: str):
        html = response.content.decode()
        header = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.DOTALL)
        tab = re.search(r"<title>(.*?)</title>", html, re.DOTALL)
        self.assertEqual(header.group(1).strip(), title)
        self.assertTrue(tab.group(1).startswith(f"{title} - Structure Timers"))

    def test_should_show_title_on_timer_list(self):
        # given
        self.client.force_login(self.user)
        # when
        response = self.client.get(reverse("structuretimers:timer_list"))
        # then
        self.assertPageTitle(response, "Timers")

    def test_should_show_title_on_create_page(self):
        # given
        self.client.force_login(self.user)
        # when
        response = self.client.get(reverse("structuretimers:add"))
        # then
        self.assertPageTitle(response, "Create New Timer")

    def test_should_show_title_on_copy_page(self):
        # given
        self.client.force_login(self.user)
        # when
        response = self.client.get(
            reverse("structuretimers:copy", args=[self.timer.pk])
        )
        # then
        self.assertPageTitle(response, "Copy Timer")

    def test_should_show_title_on_edit_page(self):
        # given
        self.client.force_login(self.user)
        # when
        response = self.client.get(
            reverse("structuretimers:edit", args=[self.timer.pk])
        )
        # then
        self.assertPageTitle(response, "Edit Timer")


class TestAppMenu(NoSocketsTestCase):
    """The menu shows the timer list and the current page when it is another one."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user = UserWithCreateFactory()
        cls.timer = TimerFactory(user=cls.user)

    def menu_entries(self, response: HttpResponse) -> list[tuple[str, bool]]:
        """Return name and active state of all entries in the app menu."""
        html = response.content.decode()
        menu = re.search(r'<ul id="nav-left".*?</ul>', html, re.DOTALL).group()
        links = re.findall(r'<a class="([^"]*)"[^>]*>(.*?)</a>', menu, re.DOTALL)
        return [(name.strip(), "active" in css.split()) for css, name in links]

    def test_should_show_only_timers_on_timer_list(self):
        # given
        self.client.force_login(self.user)
        # when
        response = self.client.get(reverse("structuretimers:timer_list"))
        # then
        self.assertEqual(self.menu_entries(response), [("Timers", True)])

    def test_should_also_show_current_page_on_other_pages(self):
        # given
        self.client.force_login(self.user)
        # when
        response = self.client.get(
            reverse("structuretimers:edit", args=[self.timer.pk])
        )
        # then
        self.assertEqual(
            self.menu_entries(response), [("Timers", False), ("Edit Timer", True)]
        )


class TestSelect2Views_StructureTypes(NoSocketsTestCase):
    view_name = "structuretimers:select2_structure_types"

    def test_should_return_structure_types(self):
        # given
        CitadelTypeFactory(id=35832, name="Astrahus")
        CitadelTypeFactory()
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get(
            reverse("structuretimers:select2_structure_types"), data={"term": "ast"}
        )

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = json_response_to_python(response)
        self.assertEqual(data, {"results": [{"id": 35832, "text": "Astrahus"}]})

    def test_should_return_empty_structure_types_list(self):
        # given
        CitadelTypeFactory(id=35832, name="Astrahus")
        CitadelTypeFactory()
        self.client.force_login(UserWithAccessFactory())

        # when
        response = self.client.get(reverse("structuretimers:select2_structure_types"))

        # then
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = json_response_to_python(response)
        self.assertEqual(data, {"results": None})
