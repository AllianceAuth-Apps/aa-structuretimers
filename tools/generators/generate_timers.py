"""Generate random timers."""

import datetime as dt
import random

from faker import Faker

from app_utils.scripts import start_django

from structuretimers.constants import EveTypeId

start_django()

MAX_TIMERS = 20
fake = Faker()


def weighted_choice(weights: dict):
    """Return a random key, picked by its weight."""
    return random.choices(list(weights), weights=list(weights.values()))[0]


def main():
    from django.utils.timezone import now
    from eveuniverse.models import EveSolarSystem, EveType

    from structuretimers.models import Timer

    timers_upwell = {
        Timer.Type.ANCHORING: 1,
        Timer.Type.ARMOR: 5,
        Timer.Type.HULL: 5,
        Timer.Type.UNANCHORING: 1,
    }

    # structure type: (weight, timer types with weights)
    structures = {
        EveTypeId.ATHANOR: (20, {**timers_upwell, Timer.Type.MOONMINING: 5}),
        EveTypeId.RAITARU: (20, timers_upwell),
        EveTypeId.ASTRAHUS: (10, timers_upwell),
        EveTypeId.KEEPSTAR: (1, timers_upwell),
        EveTypeId.FORTIZAR: (5, timers_upwell),
        EveTypeId.ANSIBLEX: (5, timers_upwell),
        EveTypeId.CUSTOMS_OFFICE: (20, {Timer.Type.FINAL: 1}),
        EveTypeId.CALDARI_CONTROL_TOWER: (
            20,
            {Timer.Type.HULL: 1, Timer.Type.FINAL: 1},
        ),
    }
    structure_weights = {type_id: weight for type_id, (weight, _) in structures.items()}

    print("Loading structure types...")
    for type_id in structures:
        EveType.objects.get_or_create_esi(id=type_id)

    eve_solar_system_ids = EveSolarSystem.objects.values_list("id", flat=True)

    print(f"Generating {MAX_TIMERS} timers...")
    for _ in range(MAX_TIMERS):
        date = now() + dt.timedelta(
            days=random.randint(1, 100), hours=random.randint(0, 23)
        )
        type_id = weighted_choice(structure_weights)
        _, timer_types = structures[type_id]
        Timer.objects.create(
            timer_type=weighted_choice(timer_types),
            eve_solar_system_id=random.choice(eve_solar_system_ids),
            structure_type_id=type_id,
            date=date,
            structure_name=fake.city(),
            objective=random.choice(Timer.Objective.values),
            owner_name=fake.company(),
        )

    print(f"{MAX_TIMERS} timers generated.")


if __name__ == "__main__":
    main()
