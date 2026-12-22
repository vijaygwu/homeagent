"""A column of texts for the vendors' records.

Django's own field for a list of one type needs `django.contrib.postgres`
among the installed apps, which this project does not have and which one
column does not ask for. The driver gives a list and takes one by itself."""

from collections.abc import Sequence
from typing import TYPE_CHECKING

from django.db import models
from django.db.backends.base.base import BaseDatabaseWrapper

if TYPE_CHECKING:
    _TextsField = models.Field[Sequence[str], list[str]]
else:
    _TextsField = models.Field


class TextArrayField(_TextsField):
    """A `text[]`, read and written as a list of texts."""

    def db_type(self, connection: BaseDatabaseWrapper) -> str:
        return "text[]"
