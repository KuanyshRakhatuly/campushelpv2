import pytest
from django.core.management import call_command

from accounts.models import User

PASSWORD = "campus-demo-2026"


@pytest.fixture
def demo(db):
    call_command("seed_demo", verbosity=0)


@pytest.fixture
def student(demo):
    return User.objects.get(username="student")


@pytest.fixture
def other_student(demo):
    return User.objects.get(username="aruzhan")


@pytest.fixture
def dean(demo):
    return User.objects.get(username="dean")


@pytest.fixture
def it_staff(demo):
    return User.objects.get(username="itsupport")


@pytest.fixture
def login(client):
    def _login(user):
        client.force_login(user)
        return client

    return _login
