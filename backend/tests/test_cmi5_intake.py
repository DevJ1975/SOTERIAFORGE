"""Statement intake costs the same number of queries however big the batch."""

# ruff: noqa: F811 (the imported `lesson` fixture is requested by name)

import uuid

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.standards.models import AuStatement, Statement
from tests.test_cmi5 import lesson, send, started, statement  # noqa: F401

pytestmark = pytest.mark.django_db

EVENT = "https://soteriaforge.com/xapi/verbs/checked-gauge"


def batch(launched, n):
    return [statement(launched, EVENT, id=str(uuid.uuid4())) for _ in range(n)]


def test_a_batch_costs_a_fixed_number_of_queries_and_a_retry_writes_nothing(lesson):
    launched, client = started(lesson)
    with CaptureQueriesContext(connection) as small:
        assert send(client, batch(launched, 5)).status_code == 200
    large_batch = batch(launched, 40)
    with CaptureQueriesContext(connection) as large:
        assert send(client, large_batch).status_code == 200
    assert len(large) == len(small)
    stored = AuStatement.objects.count()
    queued = Statement.objects.count()
    assert send(client, large_batch).status_code == 200  # a retry
    assert (AuStatement.objects.count(), Statement.objects.count()) == (stored, queued)
    changed = [dict(large_batch[0], result={"score": {"scaled": 0.5}})]
    assert send(client, changed).status_code == 409
