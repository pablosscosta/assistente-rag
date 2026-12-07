import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext


@pytest.mark.django_db
def test_health_answers_without_touching_the_database() -> None:
    with CaptureQueriesContext(connection) as queries:
        response = Client().get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert len(queries) == 0
