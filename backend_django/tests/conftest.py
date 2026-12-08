import pytest


@pytest.fixture(scope="session", autouse=True)
def allow_live_stockali_db(django_db_blocker):
    """Allow tests to run non-destructively against the existing seeded PostgreSQL+PostGIS database."""
    with django_db_blocker.unblock():
        yield
