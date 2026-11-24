"""manage.py generate_world: write the synthetic company and its events."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand

from world import params
from world.generator import EVENTS_FILE, WORLD_FILE, write_world


class Command(BaseCommand):
    help = (
        "Write world.json and events.jsonl for one seed and scale into a "
        "folder, and delete the loader's id-map.json and load-report.json "
        "there. The same seed, scale and lockfile give the same bytes."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--seed", type=int, required=True)
        parser.add_argument("--scale", choices=list(params.SCALES), required=True)
        parser.add_argument("--out", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        out_dir: Path = options["out"]
        world, events = write_world(out_dir, options["seed"], options["scale"])
        self.stdout.write(
            f"{out_dir / WORLD_FILE}: {len(world['associations'])} associations, "
            f"{len(world['units'])} units, {len(world['persons'])} persons, "
            f"{len(world['vendors'])} vendors"
        )
        self.stdout.write(f"{out_dir / EVENTS_FILE}: {len(events)} events")
