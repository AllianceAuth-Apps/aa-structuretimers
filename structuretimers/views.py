"""Views."""

import contextlib
import math
from collections.abc import Iterable
from copy import deepcopy

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.html import escape, format_html, format_html_join
from django.utils.safestring import mark_safe
from django.utils.timezone import now
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)
from eveuniverse.models import EveSolarSystem, EveType

from allianceauth.eveonline.evelinks import dotlan
from allianceauth.services.hooks import get_extension_logger
from app_utils.views import (
    JSONResponseMixin,
    link_html,
    yesno_str,
)

from structuretimers.app_settings import (
    STRUCTURETIMERS_DEFAULT_PAGE_LENGTH,
    STRUCTURETIMERS_PAGING_ENABLED,
)
from structuretimers.forms import TimerForm
from structuretimers.models import DistancesFromStaging, StagingSystem, Timer
from structuretimers.selectors import supported_eve_types

logger = get_extension_logger(__name__)
DATETIME_FORMAT = "%Y-%m-%d %H:%M"
MAX_HOURS_PASSED = 2


def bootstrap5_label_html(text: str, label: str = "secondary") -> str:
    """Return HTML for a Bootstrap 5 label."""
    return format_html('<span class="badge text-bg-{}">{}</span>', label, text)


class PageTitleMixin:
    """Add the page title to the context, for the page header and browser tab."""

    page_title = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = self.page_title
        return context


class TimerListView(
    LoginRequiredMixin, PermissionRequiredMixin, PageTitleMixin, TemplateView
):
    """View for showing a list of timer."""

    page_title = gettext_lazy("Timers")
    template_name = "structuretimers/timer_list.html"
    permission_required = "structuretimers.basic_access"

    def get_context_data(self, **kwargs):
        staging_systems_qs = StagingSystem.objects.select_related(
            "eve_solar_system", "eve_solar_system__eve_constellation__eve_region"
        ).filter(eve_solar_system__isnull=False)
        selected_staging_system = None
        staging_system_name = self.request.GET.get("staging")
        if staging_system_name:
            with contextlib.suppress(StagingSystem.DoesNotExist, ValueError):
                selected_staging_system = staging_systems_qs.get(
                    eve_solar_system__name=self.request.GET.get("staging")
                )
        if not selected_staging_system:
            selected_staging_system = staging_systems_qs.filter(is_main=True).first()
            if not selected_staging_system:
                selected_staging_system = staging_systems_qs.first()
        stageing_systems = staging_systems_qs.order_by("eve_solar_system__name")
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "current_time": now().strftime("%H:%M"),
                "max_hours_expired": MAX_HOURS_PASSED,
                "data_tables_page_length": STRUCTURETIMERS_DEFAULT_PAGE_LENGTH,
                "data_tables_paging": STRUCTURETIMERS_PAGING_ENABLED,
                "selected_staging_system": selected_staging_system,
                "stageing_systems": stageing_systems,
                "tab": self.request.GET.get("tab", "current"),
            }
        )
        return context


class TimerListDataView(
    LoginRequiredMixin, PermissionRequiredMixin, JSONResponseMixin, ListView
):
    """Produce timer list in JSON for AJAX call."""

    model = Timer
    permission_required = "structuretimers.basic_access"

    def render_to_response(self, context, **response_kwargs):
        return self.render_to_json_response(context, **response_kwargs)

    def get_queryset(self):
        qs = super().get_queryset()
        timers_qs = qs.visible_to_user(self.request.user)
        timers_qs = timers_qs.filter_by_tab(
            tab_name=self.kwargs.get("tab_name"), max_hours_passed=MAX_HOURS_PASSED
        )
        timers_qs = timers_qs.select_related(
            "eve_solar_system",
            "eve_solar_system__eve_constellation__eve_region",
            "structure_type",
            "structure_type__eve_group",
            "eve_character",
            "eve_corporation",
            "eve_alliance",
        )
        return timers_qs

    def get_data(self, context):  # noqa: ARG002
        data = []
        timers: Iterable[Timer] = self.object_list
        distances_map = self._fetch_distances_map()
        for timer in timers:
            solar_system = timer.eve_solar_system
            system_name = solar_system.name if solar_system else ""
            region_name = (
                solar_system.eve_constellation.eve_region.name if solar_system else ""
            )
            location = self._calc_location_for_timer(timer, system_name, region_name)
            distances = distances_map.get(timer.id)
            structure = self._calc_structure_for_timer(timer)
            is_restricted, objective = self._calc_objective(timer)
            owner_name, name = self._calc_owner_name(timer)
            visibility = self._calc_visibility(timer)
            distances_light_years = distances.light_years if distances else None
            data.append(
                {
                    "id": timer.id,
                    "local_time": timer.date.isoformat() if timer.date else "",
                    "date": timer.date.isoformat() if timer.date else "",
                    "location": location,
                    "structure_details": structure,
                    "name_objective": name,
                    "owner": objective,
                    # "creator": creator,
                    "distance": {
                        "display": self._calc_distance_text(distances),
                        "sort": distances_light_years,
                    },
                    "distance_light_years": distances_light_years,
                    "distance_jumps": distances.jumps if distances else None,
                    "actions": self._get_data_actions(timer),
                    "timer_type_name": timer.get_timer_type_display(),
                    "objective_name": timer.get_objective_display(),
                    # DataTables inserts these into the page as HTML
                    "system_name": escape(system_name),
                    "region_name": escape(region_name),
                    "structure_type_name": escape(timer.structure_type.name),
                    "owner_name": escape(owner_name),
                    "visibility": escape(visibility),
                    "opsec_str": yesno_str(timer.is_opsec),
                    "is_opsec": timer.is_opsec,
                    "is_passed": timer.date < now() if timer.date else None,
                    "is_important": timer.is_important,
                    "is_restricted": is_restricted,
                    "last_updated_at": timer.last_updated_at.isoformat(),
                }
            )

        return data

    def _calc_visibility(self, timer):
        if timer.eve_corporation:
            corporation_name = timer.eve_corporation.corporation_name
        else:
            corporation_name = "-"

        visibility = ""
        if timer.visibility == Timer.Visibility.ALLIANCE and timer.eve_alliance:
            visibility = timer.eve_alliance.alliance_name
        elif timer.visibility == Timer.Visibility.CORPORATION:
            visibility = corporation_name
        return visibility

    def _calc_owner_name(self, timer):
        if timer.owner_name:
            owner_name = timer.owner_name
            owner = owner_name
        else:
            owner = "-"
            owner_name = ""

        structure_name = timer.structure_name if timer.structure_name else "-"
        name = format_html("{}<br>{}", structure_name, owner)
        return owner_name, name

    def _calc_objective(self, timer):
        tags = []
        is_restricted = False
        if timer.is_opsec:
            tags.append(bootstrap5_label_html("OPSEC", "danger"))
            is_restricted = True

        if timer.visibility != Timer.Visibility.UNRESTRICTED:
            tags.append(bootstrap5_label_html(timer.get_visibility_display(), "info"))
            is_restricted = True

        if timer.is_important:
            tags.append(bootstrap5_label_html("Important", "warning"))

        objective = format_html(
            "{}<br>{}",
            bootstrap5_label_html(
                timer.get_objective_display(), timer.label_type_for_objective()
            ),
            format_html_join(" ", "{}", ((tag,) for tag in tags)),
        )

        return is_restricted, objective

    def _calc_structure_for_timer(self, timer):
        if timer.structure_type:
            structure_type_icon_url = timer.structure_type.icon_url(size=64)
            structure_type_name = timer.structure_type.name
        else:
            structure_type_icon_url = ""
            structure_type_name = "(unknown)"

        context = {
            "type_icon_url": structure_type_icon_url,
            "type_name": structure_type_name,
            "timer_name": timer.get_timer_type_display(),
            "timer_style": timer.label_type_for_timer_type(),
        }
        return render_to_string("structuretimers/partials/structure_box.html", context)

    @staticmethod
    def _calc_location_for_timer(timer: Timer, system_name: str, region_name: str):
        if system_name:
            location = link_html(dotlan.solar_system_url(system_name), system_name)
        else:
            location = format_html("{}", "(unknown)")
        if timer.location_details:
            location += format_html("<br><em>{}</em>", timer.location_details)

        if region_name:
            location += format_html("<br>{}", region_name)
        return location

    def _fetch_distances_map(self) -> dict[int, DistancesFromStaging]:
        """Return distances from the selected staging system by timer ID."""
        staging_system_pk = self.request.GET.get("staging")
        if not staging_system_pk:
            return {}
        return {
            obj.timer_id: obj
            for obj in DistancesFromStaging.objects.filter(
                staging_system__pk=staging_system_pk
            )
        }

    @staticmethod
    def _calc_distance_text(distances: DistancesFromStaging | None) -> str:
        if not distances:
            return "?"
        light_years_text = (
            f"{math.ceil(distances.light_years * 10) / 10} ly"
            if distances.light_years is not None
            else "N/A"
        )
        jumps_text = (
            f"{distances.jumps} jumps" if distances.jumps is not None else "N/A"
        )
        return format_html("{}<br>{}", light_years_text, jumps_text)

    def _get_data_actions(self, timer: Timer) -> str:
        details_button = self._details_button_html(timer)
        actions_menu = self._actions_menu_html(timer)
        if not actions_menu:
            return details_button
        return format_html("{}&nbsp;{}", details_button, actions_menu)

    def _details_button_html(self, timer: Timer) -> str:
        if not timer.details_image_url and not timer.details_notes:
            # An invisible button keeps the menu button at the same place in all rows.
            return mark_safe(
                '<button type="button" class="btn btn-secondary invisible" '
                'aria-hidden="true" disabled>'
                '<i class="fas fa-search-plus"></i>'
                "</button>"
            )
        return format_html(
            '<button type="button" class="btn btn-secondary" title="{}" '
            'data-bs-toggle="modal" data-bs-target="#modalTimerDetails" '
            'data-timerpk="{}">'
            '<i class="fas fa-search-plus"></i>'
            "</button>",
            _("Show details of this timer"),
            timer.pk,
        )

    def _actions_menu_html(self, timer: Timer) -> str:
        """Return a dropdown menu with the actions the user may do on this timer.

        Returns an empty string when the user may do none.
        The fixed popper strategy keeps the menu from being clipped
        by the scrolling table container.
        """
        user = self.request.user
        can_edit = timer.user_can_edit(user)
        items = []
        if can_edit:
            items.append(
                self._menu_item_html(
                    reverse("structuretimers:edit", args=(timer.pk,)),
                    "far fa-edit",
                    _("Edit"),
                )
            )
        if user.has_perm("structuretimers.create_timer"):
            items.append(
                self._menu_item_html(
                    reverse("structuretimers:copy", args=(timer.pk,)),
                    "far fa-copy",
                    _("Copy"),
                )
            )
        if can_edit:
            items.append(mark_safe('<li><hr class="dropdown-divider"></li>'))
            items.append(
                format_html(
                    '<li><button type="button" class="dropdown-item text-danger" '
                    'data-bs-toggle="modal" data-bs-target="#modalDeleteTimer" '
                    'data-url="{}" data-name="{}">'
                    '<i class="far fa-trash-alt fa-fw me-2"></i>{}</button></li>',
                    reverse("structuretimers:delete", args=(timer.pk,)),
                    str(timer),
                    _("Delete"),
                )
            )
        if not items:
            return ""

        label = _("More actions")
        return format_html(
            '<div class="dropdown d-inline-block">'
            '<button type="button" class="btn btn-secondary" title="{}" '
            'aria-label="{}" aria-expanded="false" data-bs-toggle="dropdown" '
            'data-bs-popper-config=\'{{"strategy":"fixed"}}\'>'
            '<i class="fas fa-ellipsis-v"></i>'
            "</button>"
            '<ul class="dropdown-menu dropdown-menu-end">{}</ul>'
            "</div>",
            label,
            label,
            format_html_join("", "{}", ((item,) for item in items)),
        )

    @staticmethod
    def _menu_item_html(url: str, icon: str, text: str, css_class: str = "") -> str:
        classes = f"dropdown-item {css_class}".strip()
        return format_html(
            '<li><a class="{}" href="{}"><i class="{} fa-fw me-2"></i>{}</a></li>',
            classes,
            url,
            icon,
            text,
        )


class TimerDetailDataView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    """View for showing details of a timer."""

    permission_required = "structuretimers.basic_access"
    model = Timer

    def get_queryset(self):
        qs = super().get_queryset()
        return qs.visible_to_user(self.request.user).select_related(
            "structure_type", "eve_solar_system"
        )


class TimerManagementView(
    LoginRequiredMixin, PermissionRequiredMixin, PageTitleMixin, View
):
    """View for editing a timer."""

    model = Timer
    form_class = TimerForm

    def send_success_message(self, keyword: str) -> None:
        """Inform user about result of his action via message."""
        timer = self.object
        messages.info(self.request, f"{keyword}: {timer}.")


class AddUpdateMixin:
    def get_form_kwargs(self):
        """Inject the request user into the kwargs passed to the form."""
        kwargs = super().get_form_kwargs()
        kwargs.update({"user": self.request.user})
        return kwargs


class CreateTimerView(TimerManagementView, AddUpdateMixin, CreateView):
    template_name_suffix = "_create_form"
    permission_required = (
        "structuretimers.basic_access",
        "structuretimers.create_timer",
    )
    page_title = gettext_lazy("Create New Timer")

    def form_valid(self, form):
        result = super().form_valid(form)
        timer = self.object
        logger.info(
            "Created new timer in %s at %s by user %s",
            timer.eve_solar_system,
            timer.date,
            self.request.user,
        )
        self.send_success_message(_("Added"))
        return result


class EditTimerMixin:
    permission_required = "structuretimers.basic_access"

    def dispatch(self, request, *args, **kwargs):
        # Check object-level permission before processing the request - an
        # edit/delete mutates the DB immediately, so checking afterward
        # would be too late.
        if request.user.is_authenticated and self.has_permission():
            self.object = self.get_object()
            can_view = (
                Timer.objects.filter(pk=self.object.pk)
                .visible_to_user(self.request.user)
                .exists()
            )
            can_edit = self.object.user_can_edit(self.request.user)
            if not can_view or not can_edit:
                raise PermissionDenied

        return super().dispatch(request, *args, **kwargs)


class EditTimerView(EditTimerMixin, TimerManagementView, AddUpdateMixin, UpdateView):
    template_name_suffix = "_update_form"
    page_title = gettext_lazy("Edit Timer")

    def form_valid(self, form):
        result = super().form_valid(form)
        self.send_success_message(_("Updated"))
        return result


class CopyTimerView(CreateTimerView):
    page_title = gettext_lazy("Copy Timer")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        old_obj = get_object_or_404(
            Timer.objects.visible_to_user(self.request.user), pk=self.kwargs["pk"]
        )
        new_obj = deepcopy(old_obj)
        new_obj.pk = None
        new_obj.date = None
        kwargs["instance"] = deepcopy(new_obj)
        return kwargs


class RemoveTimerView(
    EditTimerMixin,
    LoginRequiredMixin,
    PermissionRequiredMixin,
    DeleteView,
):
    """Delete a timer. Users confirm in a modal on the timer list."""

    model = Timer
    http_method_names = ["post"]

    def form_valid(self, form):
        timer_name = str(self.object)
        response = super().form_valid(form)
        messages.success(self.request, _("Deleted %s.") % timer_name)
        return response

    def get_success_url(self) -> str:
        return self.object.get_absolute_url()


class Select2SolarSystemsView(JSONResponseMixin, ListView):
    """Dynamically generated list of solar systems for select2 widget."""

    model = EveSolarSystem

    def get_queryset(self):
        qs = super().get_queryset()
        term = self.request.GET.get("term")
        if not term:
            return qs.none()
        return qs.filter(name__istartswith=term)

    def get_context_data(self, **kwargs):
        if self.object_list:
            solar_systems = self.object_list.values("id", "name")
            results = [{"id": row["id"], "text": row["name"]} for row in solar_systems]
            results = sorted(results, key=lambda d: d["text"])
        else:
            results = None
        return {"results": results}

    def render_to_response(self, context, **response_kwargs):
        return self.render_to_json_response(context, **response_kwargs)


class Select2StructureTypesView(JSONResponseMixin, ListView):
    """Dynamically generated list of types for select2 widget."""

    def get_queryset(self):
        term = self.request.GET.get("term")
        if not term:
            return EveType.objects.none()

        qs = supported_eve_types()
        return qs.filter(name__icontains=term)

    def get_context_data(self, **kwargs):
        if self.object_list:
            results = [
                {"id": row["id"], "text": row["name"]}
                for row in self.object_list.values("id", "name").order_by("name")
            ]
            results = sorted(results, key=lambda d: d["text"])
        else:
            results = None
        return {"results": results}

    def render_to_response(self, context, **response_kwargs):
        return self.render_to_json_response(context, **response_kwargs)
