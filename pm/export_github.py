"""Выгрузка данных проекта из GitHub в JSON-снимок (вход для DORA, метрик потока, статус-бота, дашборда).

    GITHUB_TOKEN=... python pm/export_github.py OWNER/REPO
    → pm/data/github/OWNER_REPO/{issues,issue_events,pulls,commits,ci_runs,cd_runs,deployments}.json

Снимок кладётся в git: метрики в отчётах воспроизводимы и «выгружены из инструмента, а не придуманы».
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from pm import gh

DATA = Path(__file__).resolve().parent / "data" / "github"


def export(repo: str, since: str | None = None, ci: str = "ci.yml", cd: str = "cd.yml") -> Path:
    out = DATA / repo.replace("/", "_")
    out.mkdir(parents=True, exist_ok=True)
    base = f"/repos/{repo}"
    since_param = {"since": since} if since else {}
    issues_and_prs = gh.get_all(f"{base}/issues", {"state": "all", **since_param})
    snapshot = {
        # /issues возвращает и PR — оставляем только настоящие issues
        "issues": [i for i in issues_and_prs if "pull_request" not in i],
        "issue_events": gh.get_all(f"{base}/issues/events"),
        "pulls": gh.get_all(f"{base}/pulls", {"state": "all"}),
        "commits": gh.get_all(f"{base}/commits", since_param),
        "ci_runs": gh.get_all(f"{base}/actions/workflows/{ci}/runs", {"branch": "main"}, key="workflow_runs"),
        "cd_runs": gh.get_all(f"{base}/actions/workflows/{cd}/runs", key="workflow_runs"),
        "deployments": gh.get_all(f"{base}/deployments"),
    }
    for dep in snapshot["deployments"]:
        dep["statuses"] = gh.get_all(f"{base}/deployments/{dep['id']}/statuses", max_pages=1)
    for name, data in snapshot.items():
        (out / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "_meta.json").write_text(json.dumps({"repo": repo, "exported_at": dt.datetime.now(dt.UTC).isoformat()}), encoding="utf-8")
    print(f"{repo}: " + ", ".join(f"{k}={len(v)}" for k, v in snapshot.items()) + f" → {out}")
    return out


def load(repo_dir: str | Path) -> dict:
    repo_dir = Path(repo_dir)
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in repo_dir.glob("*.json")}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", help="OWNER/REPO")
    ap.add_argument("--since", help="ISO-дата: только issues/коммиты после неё")
    ap.add_argument("--ci-workflow", default="ci.yml")
    ap.add_argument("--cd-workflow", default="cd.yml")
    a = ap.parse_args()
    export(a.repo, a.since, a.ci_workflow, a.cd_workflow)
