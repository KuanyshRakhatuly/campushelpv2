from django.db.models import F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from helpdesk.models import Department

from .models import Article

STOP_WORDS = {"как", "что", "где", "мне", "мой", "моя", "для", "это", "the", "how", "what", "and", "қалай", "қайда", "және", "керек"}


def search_articles(query: str, limit: int = 20):
    words = [w for w in query.lower().split() if len(w) > 2 and w not in STOP_WORDS][:8]
    qs = Article.objects.filter(is_published=True)
    if not words:
        return qs.none()
    cond = Q()
    for w in words:
        stem = w[:6] if len(w) > 6 else w
        cond |= Q(title__icontains=stem) | Q(tags__icontains=stem) | Q(summary__icontains=stem) | Q(body__icontains=stem)
    return qs.filter(cond).order_by("-views")[:limit]


def article_list(request):
    q = request.GET.get("q", "").strip()
    dept = request.GET.get("department", "")
    articles = search_articles(q, 50) if q else Article.objects.filter(is_published=True).select_related("department")
    if dept and not q:
        articles = articles.filter(department__code=dept)
    return render(
        request,
        "knowledge/list.html",
        {
            "articles": articles,
            "q": q,
            "department": dept,
            "departments": Department.objects.all(),
            "popular": Article.objects.filter(is_published=True).order_by("-views")[:5],
        },
    )


def article_detail(request, slug):
    article = get_object_or_404(Article, slug=slug, is_published=True)
    Article.objects.filter(pk=article.pk).update(views=F("views") + 1)
    voted = request.session.get("kb_votes", [])
    related = Article.objects.filter(is_published=True, department=article.department).exclude(pk=article.pk)[:4]
    return render(request, "knowledge/detail.html", {"article": article, "already_voted": article.pk in voted, "related": related})


@require_POST
def article_vote(request, slug):
    article = get_object_or_404(Article, slug=slug, is_published=True)
    voted = request.session.get("kb_votes", [])
    if article.pk not in voted:
        field = "helpful_yes" if request.POST.get("helpful") == "yes" else "helpful_no"
        Article.objects.filter(pk=article.pk).update(**{field: F(field) + 1})
        voted.append(article.pk)
        request.session["kb_votes"] = voted
    if request.POST.get("helpful") == "no":
        return redirect(f"/tickets/new/?from_article={article.slug}")
    return redirect(article)


@require_GET
def suggest_api(request):
    """Подсказки статей при вводе темы обращения (снижение числа обращений)."""
    q = request.GET.get("q", "")[:200]
    results = [{"title": a.title, "summary": a.summary, "url": a.get_absolute_url()} for a in search_articles(q, 3)]
    return JsonResponse({"results": results})
