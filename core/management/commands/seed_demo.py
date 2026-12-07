from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from community.models import Post, Section, Topic
from core import seed_data as d
from core.models import Announcement
from helpdesk.classifier import classify_baseline, load_categories
from helpdesk.models import CannedResponse, Category, Department, Ticket, TicketEvent, TicketMessage
from knowledge.models import Article


class Command(BaseCommand):
    help = "Заполняет базу демо-данными (вымышленные люди и обращения)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Удалить существующие демо-данные перед загрузкой")

    @transaction.atomic
    def handle(self, *args, **opts):
        # Демо-данные создают суперпользователя admin с публично известным паролем (DEMO_PASSWORD).
        # Случайный запуск на проде = открытая админка, поэтому без явного DEMO_MODE=1 отказываемся.
        if not settings.DEMO_MODE:
            raise CommandError("seed_demo создаёт учётки с известным паролем. Запуск разрешён только при DEMO_MODE=1 (демо-стенд).")
        if opts["reset"]:
            TicketEvent.objects.all().delete()
            TicketMessage.objects.all().delete()
            Ticket.objects.all().delete()
            Post.objects.all().delete()
            Topic.objects.all().delete()
            Announcement.objects.all().delete()
            Article.objects.all().delete()

        depts = {}
        for code, ru, kk, en, icon, loc, hours, email, desc in d.DEPARTMENTS:
            depts[code], _ = Department.objects.update_or_create(
                code=code,
                defaults=dict(name=ru, name_kk=kk, name_en=en, icon=icon, location=loc, working_hours=hours, email=email, description=desc),
            )
        cats = {}
        for dept, code, ru, kk, en, sla, frt, kw in d.CATEGORIES:
            cats[code], _ = Category.objects.update_or_create(
                code=code,
                defaults=dict(
                    department=depts[dept], name=ru, name_kk=kk, name_en=en, sla_hours=sla, first_response_hours=frt, keywords=kw
                ),
            )

        users = {}
        admin, created = User.objects.get_or_create(
            username="admin", defaults=dict(first_name="Админ", last_name="Системы", role=User.Role.ADMIN, is_staff=True, is_superuser=True)
        )
        if created:
            admin.set_password(d.DEMO_PASSWORD)
            admin.save()
        users["admin"] = admin
        for username, first, last, dept, _admin in d.STAFF:
            u, created = User.objects.get_or_create(
                username=username,
                defaults=dict(
                    first_name=first, last_name=last, role=User.Role.STAFF, department=depts[dept], email=f"{username}@campus.example.kz"
                ),
            )
            if created:
                u.set_password(d.DEMO_PASSWORD)
                u.save()
            users[username] = u
        for username, first, last, faculty, group, course, sid in d.STUDENTS:
            u, created = User.objects.get_or_create(
                username=username,
                defaults=dict(
                    first_name=first,
                    last_name=last,
                    faculty=faculty,
                    study_group=group,
                    course_year=course,
                    student_id=sid,
                    email=f"{username}@stud.campus.example.kz",
                ),
            )
            if created:
                u.set_password(d.DEMO_PASSWORD)
                u.save()
            users[username] = u

        now = timezone.now()
        specs = load_categories()
        if not Ticket.objects.exists():
            for subject, desc, cat_code, author, status, priority, hours_ago, reply, rating in d.TICKETS:
                cat = cats[cat_code]
                created_at = now - timedelta(hours=hours_ago)
                # Подсказку считаем настоящим базовым классификатором — метрика точности на демо-стенде честная.
                pred = classify_baseline(f"{subject}\n{desc}", specs)
                t = Ticket.objects.create(
                    author=users[author],
                    category=cat,
                    subject=subject,
                    description=desc,
                    priority=priority,
                    suggested_category=cats.get(pred.code),
                    suggestion_source=pred.source,
                    suggestion_confidence=pred.confidence,
                )
                staff = cat.department.members.first()
                fields = dict(created_at=created_at, status=status, assignee=staff if status != "new" else None)
                fields["due_at"] = created_at + timedelta(hours=cat.sla_hours * Ticket.PRIORITY_SLA_FACTOR[priority])
                if reply and staff:
                    replied = created_at + timedelta(hours=min(cat.first_response_hours, max(hours_ago - 1, 1)) * 0.7)
                    msg = TicketMessage.objects.create(ticket=t, author=staff, body=reply)
                    TicketMessage.objects.filter(pk=msg.pk).update(created_at=replied)
                    fields["first_response_at"] = replied
                if status in ("resolved", "closed"):
                    fields["resolved_at"] = created_at + timedelta(hours=min(cat.sla_hours * 0.8, hours_ago - 0.5))
                if status == "closed":
                    fields["closed_at"] = fields["resolved_at"] + timedelta(hours=1)
                if rating:
                    fields["rating"] = rating
                Ticket.objects.filter(pk=t.pk).update(**fields)
                ev = TicketEvent.objects.create(ticket=t, actor=users[author], kind="created", new_value=cat.code)
                TicketEvent.objects.filter(pk=ev.pk).update(created_at=created_at)

        for slug, title, lang, dept, summary, body, tags in d.ARTICLES:
            Article.objects.update_or_create(
                slug=slug, defaults=dict(title=title, language=lang, department=depts[dept], summary=summary, body=body, tags=tags)
            )

        sections = {}
        for slug, ru, kk, en, desc, icon, order in d.SECTIONS:
            sections[slug], _ = Section.objects.update_or_create(
                slug=slug, defaults=dict(name=ru, name_kk=kk, name_en=en, description=desc, icon=icon, order=order)
            )
        if not Topic.objects.exists():
            for sec, author, title, body, replies in d.TOPICS:
                topic = Topic.objects.create(section=sections[sec], author=users[author], title=title, body=body)
                for r_author, r_body in replies:
                    Post.objects.create(topic=topic, author=users[r_author], body=r_body)

        if not Announcement.objects.exists():
            for title, body, aud, aud_val, dept, pinned in d.ANNOUNCEMENTS:
                Announcement.objects.create(
                    title=title, body=body, audience=aud, audience_value=aud_val, department=depts[dept], is_pinned=pinned, author=admin
                )

        for dept, title, body in d.CANNED:
            CannedResponse.objects.get_or_create(department=depts[dept], title=title, defaults={"body": body})

        self.stdout.write(self.style.SUCCESS(f"Демо-данные загружены. Пароль всех демо-учёток: {d.DEMO_PASSWORD}"))
