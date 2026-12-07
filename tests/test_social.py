"""Сообщество, личные сообщения, объявления, справочник, поиск: сценарии и права доступа."""

from django.urls import reverse

from community.models import Report, Section, Topic
from core.models import Announcement
from messaging.models import Conversation, Message


def test_topic_lifecycle(login, student, other_student):
    section = Section.objects.first()
    client = login(student)
    resp = client.post(
        reverse("community:topic_create", args=[section.slug]), {"title": "Где взять справку-вызов?", "body": "Нужна к сессии"}
    )
    topic = Topic.objects.get(title="Где взять справку-вызов?")
    assert resp.status_code == 302 and topic.author == student

    # Ответ другого студента → уведомление автору темы.
    login(other_student).post(topic.get_absolute_url(), {"body": "В деканате, окно 3"})
    post = topic.posts.get()
    assert student.notifications.filter(url=topic.get_absolute_url()).exists()

    # Лайк ставится и снимается повторным нажатием.
    client = login(student)
    client.post(reverse("community:like", args=[post.pk]))
    assert post.likes.filter(pk=student.pk).exists()
    client.post(reverse("community:like", args=[post.pk]))
    assert not post.likes.filter(pk=student.pk).exists()

    # Решение отмечает только автор темы (или сотрудник).
    assert login(other_student).post(reverse("community:solution", args=[post.pk])).status_code == 403
    login(student).post(reverse("community:solution", args=[post.pk]))
    topic.refresh_from_db()
    assert topic.solved_post == post


def test_report_and_moderation_rights(login, student, dean):
    topic = Topic.objects.filter(is_hidden=False).first()
    post = topic.posts.first() or topic.posts.create(author=dean, body="текст")
    login(student).post(reverse("community:report", args=[post.pk]), {"reason": "спам"})
    assert Report.objects.filter(post=post, reporter=student, reason="спам").exists()

    assert login(student).post(reverse("community:moderate", args=[topic.pk]), {"action": "lock"}).status_code == 403
    login(dean).post(reverse("community:moderate", args=[topic.pk]), {"action": "lock"})
    topic.refresh_from_db()
    assert topic.is_locked

    before = topic.posts.count()
    login(student).post(topic.get_absolute_url(), {"body": "в закрытую тему"})
    assert topic.posts.count() == before


def test_hidden_topic_visible_only_to_staff(login, student, dean):
    topic = Topic.objects.filter(is_hidden=False).first()
    login(dean).post(reverse("community:moderate", args=[topic.pk]), {"action": "hide"})
    assert login(student).get(topic.get_absolute_url()).status_code == 404
    assert login(dean).get(topic.get_absolute_url()).status_code == 200


def test_community_pages_render(login, student):
    client = login(student)
    section = Section.objects.first()
    assert client.get(reverse("community:index")).status_code == 200
    assert client.get(reverse("community:section", args=[section.slug]), {"q": "общежитие"}).status_code == 200


def test_direct_messages_and_unread(login, student, other_student):
    resp = login(student).post(reverse("messaging:start", args=[other_student.username]))
    conv = Conversation.between(student, other_student)
    assert resp["Location"] == conv.get_absolute_url()

    login(student).post(conv.get_absolute_url(), {"body": "Привет! Скинешь конспект?"})
    msg = Message.objects.get(conversation=conv)
    assert msg.read_at is None
    assert other_student.notifications.filter(url=conv.get_absolute_url()).exists()

    client = login(other_student)
    assert client.get(reverse("messaging:inbox")).status_code == 200
    client.get(conv.get_absolute_url())
    msg.refresh_from_db()
    assert msg.read_at is not None


def test_cannot_message_self(login, student):
    resp = login(student).post(reverse("messaging:start", args=[student.username]))
    assert resp["Location"] == reverse("messaging:inbox")


def test_announcements_only_staff_can_publish(login, student, dean):
    data = {"title": "Перенос пересдачи", "body": "Пересдача переносится на пятницу", "audience": "all", "audience_value": ""}
    assert login(student).post(reverse("core:announcement_create"), data).status_code == 403
    resp = login(dean).post(reverse("core:announcement_create"), data)
    assert resp.status_code == 302
    assert Announcement.objects.filter(title="Перенос пересдачи", author=dean).exists()
    assert "Перенос пересдачи" in login(student).get(reverse("core:announcements")).content.decode()


def test_directory_search_and_profile(login, student, dean):
    client = login(student)
    assert client.get(reverse("accounts:directory"), {"q": dean.last_name}).status_code == 200
    assert client.get(reverse("accounts:public_profile", args=[dean.username])).status_code == 200
    resp = client.post(
        reverse("accounts:profile"), {"first_name": "Ерлан", "last_name": "Сапаров", "bio": "Футбол и Python", "show_in_directory": "on"}
    )
    assert resp.status_code in (200, 302)


def test_global_search_and_notifications(login, student):
    client = login(student)
    assert client.get(reverse("core:search"), {"q": "eduroam"}).status_code == 200
    student.notifications.create(text="тест", url="/kb/")
    resp = client.post(reverse("core:notifications_read"), {"next": "https://evil.example.com/"})
    assert resp["Location"] == reverse("core:notifications")  # чужой next игнорируется
    assert not student.notifications.filter(is_read=False).exists()
    assert client.get(reverse("core:notifications")).status_code == 200
