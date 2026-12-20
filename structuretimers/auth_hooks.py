"""Hooks for integrating the app into Alliance Auth."""

from django.utils.translation import gettext_lazy as _

from allianceauth import hooks
from allianceauth.services.hooks import MenuItemHook, UrlHook

from . import __title__, urls


class TimersMenuItem(MenuItemHook):
    """This class ensures only authorized users will see the menu entry"""

    def __init__(self):
        """Set up the menu entry for the sidebar."""
        MenuItemHook.__init__(
            self,
            _(__title__),
            "far fa-calendar-times fa-fw",
            "structuretimers:timer_list",
            navactive=["structuretimers:"],
        )

    def render(self, request):
        """Render the menu entry, or nothing for users without access."""
        if request.user.has_perm("structuretimers.basic_access"):
            return MenuItemHook.render(self, request)
        return ""


@hooks.register("menu_item_hook")
def register_menu():
    """Register the menu entry."""
    return TimersMenuItem()


@hooks.register("url_hook")
def register_urls():
    """Register the URLs of this app."""
    return UrlHook(urls, "structuretimers", r"^structuretimers/")
