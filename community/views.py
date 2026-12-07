from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Max, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from core.models import Notification

from .forms import PostForm, TopicForm
from .models import Post, Report, Section, Topic

TOPIC_ORDER = ("-is_pinned", "-last_activity_at")


def _visible_topics(user):
    # Явный order_by: с Django 3.1 Meta.ordering не применяется к запросам с GROUP BY (annotate(Count)).
    qs = Topic.objects.select_related("author", "section").order_by(*TOPIC_ORDER)
    return qs if user.is_service_staff else qs.filter(is_hidden=False)


def index(request):
    sections = Section.objects.annotate(
        topic_count=Count("topics", filter=Q(topics__is_hidden=False)), last=Max("topics__last_activity_at")
    ).order_by("order", "name")
    latest = _visible_topics(request.user).annotate(reply_count=Count("posts"))[:8]
    return render(request, "community/index.html", {"sections": sections, "latest": latest})


def section(request, slug):
    sec = get_object_or_404(Section, slug=slug)
    q = request.GET.get("q", "").strip()
    topics = _visible_topics(request.user).filter(section=sec).annotate(reply_count=Count("posts"))
    if q:
        topics = topics.filter(Q(title__icontains=q) | Q(body__icontains=q))
    page = Paginator(topics, 20).get_page(request.GET.get("page"))
    return render(request, "community/section.html", {"section": sec, "page": page, "q": q})


def topic_create(request, slug):
    sec = get_object_or_404(Section, slug=slug)
    form = TopicForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        topic = form.save(commit=False)
        topic.section = sec
        topic.author = request.user
        topic.save()
        return redirect(topic)
    return render(request, "community/topic_form.html", {"section": sec, "form": form})


def topic_detail(request, pk):
    topic = get_object_or_404(_visible_topics(request.user), pk=pk)
    posts = topic.posts.select_related("author").annotate(like_count=Count("likes"))
    if not request.user.is_service_staff:
        posts = posts.filter(is_hidden=False)
    liked = set(request.user.liked_posts.filter(topic=topic).values_list("pk", flat=True))
    form = PostForm(request.POST or None)
    if request.method == "POST":
        if topic.is_locked:
            messages.error(request, _("Тема закрыта для ответов."))
        elif form.is_valid():
            post = form.save(commit=False)
            post.topic = topic
            post.author = request.user
            post.save()
            Topic.objects.filter(pk=topic.pk).update(last_activity_at=timezone.now())
            if topic.author != request.user:
                Notification.send(topic.author, _("Новый ответ в теме «%(title)s»") % {"title": topic.title[:80]}, topic.get_absolute_url())
            return redirect(f"{topic.get_absolute_url()}#post-{post.pk}")
    return render(request, "community/topic.html", {"topic": topic, "posts": posts, "form": form, "liked": liked})


@require_POST
def post_like(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if post.likes.filter(pk=request.user.pk).exists():
        post.likes.remove(request.user)
    else:
        post.likes.add(request.user)
    return redirect(f"{post.topic.get_absolute_url()}#post-{post.pk}")


@require_POST
def mark_solution(request, pk):
    post = get_object_or_404(Post, pk=pk)
    topic = post.topic
    if request.user != topic.author and not request.user.is_service_staff:
        raise PermissionDenied
    topic.solved_post = None if topic.solved_post_id == post.pk else post
    topic.save(update_fields=["solved_post"])
    return redirect(topic)


@require_POST
def report(request, pk):
    post = get_object_or_404(Post, pk=pk)
    reason = request.POST.get("reason", "").strip()[:200] or _("Нарушение правил")
    Report.objects.create(post=post, topic=post.topic, reporter=request.user, reason=reason)
    messages.success(request, _("Жалоба отправлена модераторам."))
    return redirect(post.topic)


@require_POST
def moderate(request, pk):
    if not request.user.is_service_staff:
        raise PermissionDenied
    topic = get_object_or_404(Topic, pk=pk)
    action = request.POST.get("action")
    if action in {"pin", "lock", "hide"}:
        field = {"pin": "is_pinned", "lock": "is_locked", "hide": "is_hidden"}[action]
        setattr(topic, field, not getattr(topic, field))
        topic.save(update_fields=[field])
    elif action == "hide_post":
        Post.objects.filter(pk=request.POST.get("post"), topic=topic).update(is_hidden=True)
    return redirect(topic)
