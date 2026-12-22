from __future__ import annotations

import json
import subprocess
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.config import PROJECT_ROOT, get_settings
from backend.app.core.database import SoftwareReleaseORM, UserORM, get_db
from backend.app.core.security import require_admin
from backend.app.schemas.legal import (
    ChangelogResponse,
    SoftwareReleaseCreateRequest,
    SoftwareReleaseItem,
    SoftwareVersionInfoResponse,
)
from backend.app.services.admin_service import log_activity

router = APIRouter(tags=["Software Version"])


def _to_release_item(row: SoftwareReleaseORM) -> SoftwareReleaseItem:
    return SoftwareReleaseItem(
        id=row.id,
        version=row.version,
        git_tag=row.git_tag,
        release_date=row.release_date,
        title=row.title,
        summary=row.summary,
        new_features=json.loads(row.new_features_json or "[]"),
        bug_fixes=json.loads(row.bug_fixes_json or "[]"),
        breaking_changes=json.loads(row.breaking_changes_json or "[]"),
        previous_version=row.previous_version,
        is_current=row.is_current,
        created_by=row.created_by,
        created_at=row.created_at,
    )


def _read_git_metadata() -> tuple[str, str, list[str], list[dict[str, str]]]:
    branch = "main"
    commit = ""
    tags: list[str] = []
    commits: list[dict[str, str]] = []
    try:
        b_res = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=3,
        )
        if b_res.returncode == 0 and b_res.stdout.strip():
            branch = b_res.stdout.strip()

        c_res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=3,
        )
        if c_res.returncode == 0 and c_res.stdout.strip():
            commit = c_res.stdout.strip()

        t_res = subprocess.run(
            ["git", "tag", "--sort=-creatordate"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=3,
        )
        if t_res.returncode == 0:
            tags = [ln.strip() for ln in t_res.stdout.splitlines() if ln.strip()]

        log_res = subprocess.run(
            ["git", "log", "-n", "12", "--pretty=format:%h|%ad|%s", "--date=short"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=3,
        )
        if log_res.returncode == 0:
            for ln in log_res.stdout.splitlines():
                parts = ln.split("|", 2)
                if len(parts) == 3:
                    commits.append({"hash": parts[0], "date": parts[1], "message": parts[2]})
    except Exception:
        pass
    return branch, commit, tags, commits


@router.get("/api/version", response_model=SoftwareVersionInfoResponse)
def get_software_version_info(db: Session = Depends(get_db)) -> SoftwareVersionInfoResponse:
    settings = get_settings()
    rows = db.execute(select(SoftwareReleaseORM).order_by(desc(SoftwareReleaseORM.release_date))).scalars().all()
    current_rel = next((r for r in rows if r.is_current), rows[0] if rows else None)
    branch, commit, tags, _ = _read_git_metadata()
    if current_rel and current_rel.git_tag and current_rel.git_tag not in tags:
        tags = [current_rel.git_tag] + tags
    return SoftwareVersionInfoResponse(
        software_version=current_rel.version if current_rel else settings.software_version,
        git_branch=branch,
        git_commit=commit,
        git_tags=tags,
        current_release=_to_release_item(current_rel) if current_rel else None,
        total_releases=len(rows),
    )


@router.get("/api/version/releases", response_model=list[SoftwareReleaseItem])
def list_software_releases(db: Session = Depends(get_db)) -> list[SoftwareReleaseItem]:
    rows = db.execute(select(SoftwareReleaseORM).order_by(desc(SoftwareReleaseORM.release_date))).scalars().all()
    return [_to_release_item(r) for r in rows]


@router.get("/api/version/changelog", response_model=ChangelogResponse)
def get_software_changelog() -> ChangelogResponse:
    settings = get_settings()
    changelog_file = PROJECT_ROOT / "CHANGELOG.md"
    md = (
        changelog_file.read_text(encoding="utf-8")
        if changelog_file.exists()
        else f"# CHANGELOG\n\n## [{settings.software_version}]\n- Phiên bản hiện hành."
    )
    _, _, _, commits = _read_git_metadata()
    return ChangelogResponse(
        software_version=settings.software_version,
        changelog_markdown=md,
        git_recent_commits=commits,
    )


@router.post("/api/admin/releases", response_model=SoftwareReleaseItem, status_code=status.HTTP_201_CREATED)
def create_software_release(
    payload: SoftwareReleaseCreateRequest,
    admin: UserORM = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SoftwareReleaseItem:
    existing = db.execute(
        select(SoftwareReleaseORM).where(SoftwareReleaseORM.version == payload.version)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail=f"Phiên bản phần mềm '{payload.version}' đã tồn tại.")

    current_rel = db.execute(
        select(SoftwareReleaseORM).where(SoftwareReleaseORM.is_current.is_(True))
    ).scalar_one_or_none()
    prev_ver = current_rel.version if current_rel else None

    if payload.set_as_current and current_rel is not None:
        current_rel.is_current = False

    new_rel = SoftwareReleaseORM(
        id=f"REL-{payload.version}-{uuid.uuid4().hex[:4].upper()}",
        version=payload.version,
        git_tag=f"v{payload.version}",
        release_date=payload.release_date,
        title=payload.title.strip(),
        summary=payload.summary.strip(),
        new_features_json=json.dumps(payload.new_features, ensure_ascii=False),
        bug_fixes_json=json.dumps(payload.bug_fixes, ensure_ascii=False),
        breaking_changes_json=json.dumps(payload.breaking_changes, ensure_ascii=False),
        previous_version=prev_ver,
        is_current=payload.set_as_current,
        created_by=admin.username,
        created_at=datetime.now(timezone.utc),
    )
    db.add(new_rel)
    log_activity(
        db,
        user=admin,
        action="create_software_release",
        resource="software_version",
        target_id=new_rel.version,
        detail=f"Ghi nhận bản phát hành phần mềm v{new_rel.version}: {new_rel.title}",
    )
    db.commit()
    db.refresh(new_rel)
    return _to_release_item(new_rel)
