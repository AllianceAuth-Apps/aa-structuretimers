"""Generate many random timers for load testing."""

import datetime as dt
import random

from app_utils.scripts import start_django

start_django()

MAX_TIMERS = 20


def main():
    from django.utils.timezone import now
    from eveuniverse.models import EveSolarSystem, EveType

    from allianceauth.eveonline.models import EveCorporationInfo

    from structuretimers.constants import EveCategoryId
    from structuretimers.models import Timer

    print(f"Generating {MAX_TIMERS} timers...")
    structure_type_ids = EveType.objects.filter(
        eve_group__eve_category_id=EveCategoryId.STRUCTURE, published=True
    ).values_list("id", flat=True)
    eve_solar_system_ids = EveSolarSystem.objects.values_list("id", flat=True)
    owner_names = EveCorporationInfo.objects.values_list("corporation_name", flat=True)
    for _ in range(MAX_TIMERS):
        Timer.objects.create(
            timer_type=random.choice(Timer.Type.values),
            eve_solar_system_id=random.choice(eve_solar_system_ids),
            structure_type_id=random.choice(structure_type_ids),
            date=now()
            + dt.timedelta(days=random.randint(1, 100), hours=random.randint(0, 59)),
            structure_name="Generated Timer",
            objective=random.choice(Timer.Objective.values),
            owner_name=random.choice(owner_names),
        )

    print(f"{MAX_TIMERS} timers generated.")


if __name__ == "__main__":
    main()
