import pytest
from django.urls import reverse

from community.models import Post, Topic
from knowledge.models import Article
from messaging.models import Conversation


def test_healthz_is_public(client, db):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_pages_require_login(client, db):
    resp = client.get(reverse("core:home"))
    assert resp.status_code == 302
    assert reverse("accounts:login") in resp["Location"]


def test_home_renders_for_roles(login, student, dean):
    assert login(student).get(reverse("core:home")).status_code == 200
    assert login(dean).get(reverse("core:home")).status_code == 200


def test_kazakh_interface(login, student):
    client = login(student)
    client.cookies.load({"django_language": "kk"})
    html = client.get(reverse("core:home")).content.decode()
    assert "Менің ашық өтініштерім" in html


def test_kb_suggest_and_vote(login, student):
    client = login(student)
    data = client.get(reverse("knowledge:suggest_api"), {"q": "как подключиться к wifi eduroam"}).json()
    assert any("eduroam" in r["url"] for r in data["results"])
    art = Article.objects.get(slug="eduroam")
    client.post(reverse("knowledge:vote", args=[art.slug]), {"helpful": "yes"})
    client.post(reverse("knowledge:vote", args=[art.slug]), {"helpful": "yes"})  # повторный голос не засчитывается
    art.refresh_from_db()
    assert art.helpful_yes == 1


def test_community_hidden_post_not_shown_to_students(login, student, dean):
    topic = Topic.objects.first()
    post = Post.objects.create(topic=topic, author=dean, body="оскорбительный текст")
    login(dean).post(reverse("community:moderate", args=[topic.pk]), {"action": "hide_post", "post": post.pk})
    html = login(student).get(topic.get_absolute_url()).content.decode()
    assert "оскорбительный текст" not in html


def test_conversation_privacy(login, student, other_student, dean):
    conv = Conversation.between(student, other_student)
    assert login(student).get(conv.get_absolute_url()).status_code == 200
    assert login(dean).get(conv.get_absolute_url()).status_code == 403


def test_hidden_profile_not_public(login, student, other_student):
    other_student.show_in_directory = False
    other_student.save()
    assert login(student).get(reverse("accounts:public_profile", args=[other_student.username])).status_code == 404


@pytest.mark.parametrize("url", ["//evil.example.com", "/\\evil.example.com", "https://evil.example.com/x"])
def test_notification_open_rejects_external_redirect(login, student, url):
    note = student.notifications.create(text="x", url=url)
    resp = login(student).get(reverse("core:notification_open", args=[note.pk]))
    assert resp["Location"] == "/"


def test_notification_open_follows_local_url(login, student):
    note = student.notifications.create(text="x", url="/kb/")
    assert login(student).get(reverse("core:notification_open", args=[note.pk]))["Location"] == "/kb/"


def test_seed_demo_refuses_without_demo_mode(db, settings):
    """Постмортем-находка: seed_demo создаёт admin с известным паролем — на проде запрещено."""
    from django.core.management import CommandError, call_command

    settings.DEMO_MODE = False
    with pytest.raises(CommandError, match="DEMO_MODE=1"):
        call_command("seed_demo", verbosity=0)
