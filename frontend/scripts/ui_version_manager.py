#!/usr/bin/env python3
"""
UI Version Manager & Packager — LEGAL AI ASSISTANT (Đỗ Lê Hân / feature/frontend)
================================================================================
Tự động hóa quy trình quản lý 23 phiên bản giao diện (UI_01 -> UI_23) và đóng gói:
1. BẢO VỆ TUYỆT ĐỐI UI_01 và mọi phiên bản cũ (không ghi đè, không xóa, không sửa).
2. Khi chạy tạo phiên bản mới (`--bump`):
   - Tự động tăng số phiên bản tiếp theo (UI_06 -> UI_07 -> ... -> tối đa UI_23).
   - Lưu TOÀN BỘ mã nguồn giao diện (`src/` + `world-3d/` + `VERSION_INFO.json` + `README.md`)
     vào thư mục mới `frontend/versions/UI_XX/`.
   - Tự động cập nhật bảng lịch sử phiên bản trong `frontend/README.md`.
3. Tự động đóng gói bản giao diện hoàn chỉnh chạy độc lập vào `frontend/packaged_ui/`
   (kèm `index.html`, `portal.html`, `swagger.html`, `assets/`, 12 file MP3 `audio/`,
   `static/js/`, `data/`, `MANIFEST.json` và `MO_GIAO_DIEN_3D.bat`).
4. Nếu truyền `--push`:
   - Kiểm tra bắt buộc đang ở nhánh `feature/frontend` (chặn tuyệt đối nếu đang ở `main`/`develop`).
   - `git add frontend`, `git commit -m "feat(ui): create UI_XX"`, `git push origin feature/frontend`.

Cách dùng:
  # Chỉ đóng gói lại giao diện hiện tại vào frontend/packaged_ui/ (không tăng số phiên bản):
  python frontend/scripts/ui_version_manager.py --package-only

  # Lưu phiên bản mới (UI_07, UI_08...) + đóng gói + tự giữ nguyên bản cũ:
  python frontend/scripts/ui_version_manager.py --bump --note "Mô tả thay đổi giao diện"

  # Lưu phiên bản mới + đóng gói + tự động commit & push lên nhánh feature/frontend:
  python frontend/scripts/ui_version_manager.py --bump --note "Mô tả thay đổi" --push
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

MAX_VERSIONS = 23
FRONTEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = FRONTEND_DIR.parent
VERSIONS_DIR = FRONTEND_DIR / "versions"
SRC_DIR = FRONTEND_DIR / "src"
WORLD_DIR = FRONTEND_DIR / "world-3d"
PACKAGED_DIR = FRONTEND_DIR / "packaged_ui"
PACKAGED_ZIP = FRONTEND_DIR / "LEGAL_AI_WORLD_UI_PACKAGE.zip"
README_PATH = FRONTEND_DIR / "README.md"

IGNORE_PATTERNS = shutil.ignore_patterns(
    "node_modules", ".next", "__pycache__", "*.pyc", ".pytest_cache", ".env.local"
)


def list_existing_versions() -> list[int]:
    if not VERSIONS_DIR.exists():
        return []
    nums: list[int] = []
    for p in VERSIONS_DIR.iterdir():
        if p.is_dir():
            m = re.fullmatch(r"UI_(\d{2})", p.name)
            if m:
                nums.append(int(m.group(1)))
    return sorted(nums)


def format_version(num: int) -> str:
    return f"UI_{num:02d}"


def check_prior_versions_immutable(existing_nums: list[int]) -> None:
    """Chặn nếu bất kỳ phiên bản cũ (đặc biệt UI_01) bị chỉnh sửa hoặc xóa trong Git."""
    if not (REPO_ROOT / ".git").exists() or not existing_nums:
        return
    paths = [f"frontend/versions/{format_version(n)}" for n in existing_nums]
    res = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "status", "--porcelain", "--", *paths],
        capture_output=True,
        text=True,
    )
    if res.returncode == 0 and res.stdout.strip():
        raise RuntimeError(
            "PHÁT HIỆN THAY ĐỔI TRÊN PHIÊN BẢN CŨ (VI PHẠM QUY ĐỊNH BẤT BIẾN UI_01..UI_XX):\n"
            + res.stdout.strip()
        )


def rewrite_static_html_for_package(html: str, is_world: bool = False) -> str:
    """Chuyển đổi đường dẫn tuyệt đối `/static/...` thành đường dẫn tương đối và bật cờ static bundle."""
    out = (
        html.replace('src="/static/assets/', 'src="./assets/')
        .replace("src='/static/assets/", "src='./assets/")
        .replace('src="/static/js/', 'src="./static/js/')
        .replace("src='/static/js/", "src='./static/js/")
        .replace('href="/world"', 'href="./index.html"')
        .replace('href="/user"', 'href="./portal.html#user"')
        .replace('href="/admin"', 'href="./portal.html#admin"')
        .replace('href="/docs"', 'href="./swagger.html"')
    )
    if is_world:
        out = out.replace("'/static/assets/", "'./assets/").replace('"/static/assets/', '"./assets/')
    static_flag = '<script>window.LEGAL_AI_STATIC_BUNDLE = true;</script>'
    if "window.LEGAL_AI_STATIC_BUNDLE = true" not in out and "</head>" in out:
        out = out.replace("</head>", f"  {static_flag}\n</head>", 1)
    return out


def package_active_ui(active_version: str, existing_versions: list[str]) -> Path:
    """Đóng gói toàn bộ giao diện hiện tại vào `frontend/packaged_ui/` chạy độc lập."""
    if not WORLD_DIR.exists():
        raise FileNotFoundError(f"Không tìm thấy thư mục giao diện 3D: {WORLD_DIR}")

    # Giữ lại thư mục data/ nếu đã có sẵn dữ liệu JSON tĩnh khi đóng gói lại
    saved_data: Path | None = None
    existing_data = PACKAGED_DIR / "data"
    tmp_data = FRONTEND_DIR / ".tmp_packaged_data"
    if existing_data.exists():
        shutil.rmtree(tmp_data, ignore_errors=True)
        shutil.copytree(existing_data, tmp_data)
        saved_data = tmp_data

    shutil.rmtree(PACKAGED_DIR, ignore_errors=True)
    PACKAGED_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Copy assets, 12 MP3 audio, JS modules
    if (WORLD_DIR / "assets").exists():
        shutil.copytree(WORLD_DIR / "assets", PACKAGED_DIR / "assets", ignore=IGNORE_PATTERNS)
    if (WORLD_DIR / "audio").exists():
        shutil.copytree(WORLD_DIR / "audio", PACKAGED_DIR / "audio", ignore=IGNORE_PATTERNS)
    if (WORLD_DIR / "js").exists():
        shutil.copytree(WORLD_DIR / "js", PACKAGED_DIR / "static" / "js", ignore=IGNORE_PATTERNS)

    # 2. Khôi phục hoặc copy data JSON tĩnh nếu có sẵn trong repo
    if saved_data and saved_data.exists():
        shutil.copytree(saved_data, PACKAGED_DIR / "data")
        shutil.rmtree(saved_data, ignore_errors=True)
    elif (REPO_ROOT / "dist_package" / "data").exists():
        shutil.copytree(REPO_ROOT / "dist_package" / "data", PACKAGED_DIR / "data")

    # 3. Chuyển đổi HTML sang bản chạy độc lập
    world_html = rewrite_static_html_for_package(
        (WORLD_DIR / "world.html").read_text(encoding="utf-8"), is_world=True
    )
    (PACKAGED_DIR / "index.html").write_text(world_html, encoding="utf-8")
    (PACKAGED_DIR / "world.html").write_text(world_html, encoding="utf-8")

    for src_name, dst_name in [
        ("index.html", "portal.html"),
        ("swagger.html", "swagger.html"),
        ("video.html", "video.html"),
    ]:
        sp = WORLD_DIR / src_name
        if sp.exists():
            content = rewrite_static_html_for_package(sp.read_text(encoding="utf-8"))
            (PACKAGED_DIR / dst_name).write_text(content, encoding="utf-8")

    # 4. Tạo .nojekyll (cho GitHub Pages) & script mở nhanh trên Windows
    (PACKAGED_DIR / ".nojekyll").write_text("", encoding="utf-8")
    bat_content = """@echo off
chcp 65001 >nul
echo =====================================================================
echo   LEGAL AI WORLD 3D - BAN DONG GOI GIAO DIEN DOC LAP
echo   Dang mo may chu cuc bo tai http://127.0.0.1:4173 ...
echo =====================================================================
start "" http://127.0.0.1:4173
python -m http.server 4173 --directory "%~dp0"
pause
"""
    (PACKAGED_DIR / "MO_GIAO_DIEN_3D.bat").write_text(bat_content, encoding="utf-8")

    # 5. Ghi MANIFEST.json theo dõi phiên bản đang đóng gói & toàn bộ phiên bản cũ được bảo toàn
    file_count = sum(1 for p in PACKAGED_DIR.rglob("*") if p.is_file())
    manifest = {
        "project": "LEGAL AI ASSISTANT — 3D Interactive Legal World",
        "owner": "Đỗ Lê Hân (feature/frontend)",
        "active_version": active_version,
        "preserved_versions": existing_versions,
        "max_versions_policy": MAX_VERSIONS,
        "packaged_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_packaged_files": file_count + 1,
        "standalone_zip": PACKAGED_ZIP.name,
        "entry_points": {
            "world_3d": "index.html",
            "portal": "portal.html",
            "swagger": "swagger.html",
            "windows_launcher": "MO_GIAO_DIEN_3D.bat",
        },
    }
    (PACKAGED_DIR / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 6. Nén thành 1 tệp ZIP duy nhất để tải nhanh hoặc gửi deploy
    with zipfile.ZipFile(PACKAGED_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for fpath in sorted(PACKAGED_DIR.rglob("*")):
            if fpath.is_file():
                zf.write(fpath, f"LEGAL_AI_WORLD_{active_version}/" + fpath.relative_to(PACKAGED_DIR).as_posix())

    return PACKAGED_DIR


def update_readme_history(version_code: str, note: str) -> None:
    if not README_PATH.exists():
        return
    txt = README_PATH.read_text(encoding="utf-8")
    # Đổi trạng thái bản cũ từ "Đang sử dụng" sang "Đã lưu trữ"
    txt = txt.replace("| Đang sử dụng |", "| Đã lưu trữ |")
    new_row = f"| **{version_code}** | Đang sử dụng | {note} | `feat(ui): create {version_code}` |"
    if f"| **{version_code}** |" not in txt:
        if "## 3. Lịch sử phiên bản" in txt or "| Phiên bản |" in txt:
            txt = txt.rstrip() + "\n" + new_row + "\n"
        else:
            txt = (
                txt.rstrip()
                + "\n\n## Lịch sử phiên bản giao diện (`UI_01` – `UI_23`)\n\n"
                + "| Phiên bản | Trạng thái | Mô tả | Commit |\n"
                + "|---|---|---|---|\n"
                + new_row
                + "\n"
            )
        README_PATH.write_text(txt, encoding="utf-8")


def create_next_version(note: str) -> str:
    existing_nums = list_existing_versions()
    check_prior_versions_immutable(existing_nums)

    latest = existing_nums[-1] if existing_nums else 0
    if latest >= MAX_VERSIONS:
        raise RuntimeError(
            f"Đã đạt giới hạn tối đa {MAX_VERSIONS} phiên bản (UI_{MAX_VERSIONS:02d}). "
            "Theo quy định, không tự ghi đè phiên bản cũ — hãy hỏi người dùng cách quản lý tiếp theo."
        )

    next_num = latest + 1
    next_code = format_version(next_num)
    prev_code = format_version(latest) if latest > 0 else "NONE"
    target_dir = VERSIONS_DIR / next_code

    if target_dir.exists():
        raise FileExistsError(f"Phiên bản {next_code} đã tồn tại — từ chối ghi đè!")

    target_dir.mkdir(parents=True, exist_ok=False)
    if SRC_DIR.exists():
        shutil.copytree(SRC_DIR, target_dir / "src", ignore=IGNORE_PATTERNS)
    if WORLD_DIR.exists():
        shutil.copytree(WORLD_DIR, target_dir / "world-3d", ignore=IGNORE_PATTERNS)

    info = {
        "version": next_code,
        "created_from": prev_code,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "note": note,
        "commit_message": f"feat(ui): create {next_code}",
        "immutable_baseline": "UI_01",
    }
    (target_dir / "VERSION_INFO.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (target_dir / "README.md").write_text(
        f"# LEGAL AI WORLD — Phiên bản `{next_code}`\n\n"
        f"- **Kế thừa từ:** `{prev_code}`\n"
        f"- **Thời điểm lưu:** `{info['created_at_utc']}`\n"
        f"- **Nội dung chỉnh sửa:** {note}\n"
        f"- **Commit chuẩn:** `feat(ui): create {next_code}`\n",
        encoding="utf-8",
    )

    update_readme_history(next_code, note)
    return next_code


def git_commit_and_push(commit_msg: str, do_push: bool) -> None:
    branch = subprocess.check_output(
        ["git", "-C", str(REPO_ROOT), "branch", "--show-current"], text=True
    ).strip()
    if branch != "feature/frontend":
        raise RuntimeError(
            f"Từ chối commit/push vì đang ở nhánh '{branch}'. "
            "Bắt buộc phải chuyển sang nhánh 'feature/frontend' (không push lên main/develop)!"
        )
    subprocess.run(["git", "-C", str(REPO_ROOT), "add", "frontend"], check=True)
    subprocess.run(["git", "-C", str(REPO_ROOT), "commit", "-m", commit_msg], check=True)
    if do_push:
        subprocess.run(["git", "-C", str(REPO_ROOT), "push", "-u", "origin", "feature/frontend"], check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Quản lý 23 phiên bản UI & đóng gói giao diện LEGAL AI WORLD.")
    parser.add_argument("--bump", action="store_true", help="Tạo phiên bản UI_XX mới tự động (giữ nguyên mọi bản cũ).")
    parser.add_argument("--package-only", action="store_true", help="Chỉ đóng gói lại bản giao diện hiện tại vào packaged_ui/.")
    parser.add_argument("--note", default="Cập nhật giao diện mới", help="Mô tả nội dung chỉnh sửa cho phiên bản mới.")
    parser.add_argument("--commit", action="store_true", help="Tự động git commit trên nhánh feature/frontend.")
    parser.add_argument("--push", action="store_true", help="Tự động git commit và push lên origin feature/frontend.")
    args = parser.parse_args()

    existing_nums = list_existing_versions()
    if args.bump:
        active_code = create_next_version(args.note)
        commit_msg = f"feat(ui): create {active_code}"
        print(f"[OK] Đã tạo phiên bản mới: frontend/versions/{active_code}/ (bảo toàn 100% các bản cũ)")
    else:
        active_code = format_version(existing_nums[-1]) if existing_nums else "UI_01"
        commit_msg = f"chore(frontend): package {active_code} standalone bundle and version manager"

    all_codes = [format_version(n) for n in list_existing_versions()]
    pkg_dir = package_active_ui(active_code, all_codes)
    print(f"[OK] Đã đóng gói bản chạy độc lập ({active_code}) tại: {pkg_dir}")
    print(f"[OK] Các phiên bản được bảo toàn ({len(all_codes)}/{MAX_VERSIONS}): {', '.join(all_codes)}")

    if args.commit or args.push:
        git_commit_and_push(commit_msg, do_push=args.push)
        print(f"[OK] Git commit thành công: {commit_msg}" + (" + đã push origin feature/frontend" if args.push else ""))

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        raise SystemExit(1)
