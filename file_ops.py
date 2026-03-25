from __future__ import annotations
import os
import re
import difflib
from pathlib import Path
from dataclasses import dataclass
from config import config

SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules", ".idea", ".vscode"}


@dataclass
class FileChange:
    path: str       # target_dir 기준 상대 경로
    content: str    # 파일 전체 내용 (delete 시 빈 문자열)
    action: str     # "create" | "modify" | "delete"


def scan_directory(target_dir: Path) -> list[dict]:
    """대상 디렉토리의 소스 파일 목록을 반환."""
    extensions = set(config.INCLUDE_EXTENSIONS.split(","))
    files = []
    for root, dirs, filenames in os.walk(target_dir):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fname in sorted(filenames):
            fpath = Path(root) / fname
            if fpath.suffix not in extensions:
                continue
            rel = fpath.relative_to(target_dir).as_posix()
            size_kb = fpath.stat().st_size / 1024
            files.append({"path": rel, "size_kb": round(size_kb, 1)})
    return sorted(files, key=lambda f: f["path"])


def read_file(target_dir: Path, relative_path: str) -> str | None:
    """파일 내용을 읽어 반환. 크기 초과 시 None."""
    fpath = target_dir / relative_path
    if not fpath.exists():
        return None
    if fpath.stat().st_size / 1024 > config.MAX_FILE_SIZE_KB:
        return None
    try:
        return fpath.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None


def build_codebase_context(target_dir: Path, label: str | None = None) -> str:
    """코드베이스를 LLM 컨텍스트 문자열로 변환."""
    files = scan_directory(target_dir)
    header = f"[{label} 프로젝트 구조]" if label else "[프로젝트 구조]"
    parts = [f"{header} ({len(files)}개 파일)\n{generate_tree(target_dir)}\n"]

    loaded = 0
    for f in files:
        if loaded >= config.MAX_FILES_IN_CONTEXT:
            parts.append(f"\n... (나머지 {len(files) - loaded}개 파일 생략)")
            break
        content = read_file(target_dir, f["path"])
        if content is None:
            continue
        parts.append(f"\n=== FILE: {f['path']} ===\n{content}\n=== END FILE ===")
        loaded += 1

    return "\n".join(parts)


def generate_tree(target_dir: Path, prefix: str = "", max_depth: int = 4) -> str:
    """디렉토리 트리 문자열 생성."""
    lines = []
    _tree_recursive(target_dir, target_dir, lines, prefix, 0, max_depth)
    return "\n".join(lines)


def _tree_recursive(base: Path, current: Path, lines: list, prefix: str, depth: int, max_depth: int):
    if depth > max_depth:
        return
    entries = sorted(current.iterdir(), key=lambda p: (not p.is_dir(), p.name))
    entries = [e for e in entries if e.name not in SKIP_DIRS]
    for i, entry in enumerate(entries):
        is_last = i == len(entries) - 1
        connector = "└── " if is_last else "├── "
        lines.append(f"{prefix}{connector}{entry.name}")
        if entry.is_dir():
            ext = "    " if is_last else "│   "
            _tree_recursive(base, entry, lines, prefix + ext, depth + 1, max_depth)


def parse_llm_response(response: str) -> list[FileChange]:
    """LLM 응답에서 파일 변경 블록을 파싱."""
    changes = []

    # 삭제 블록
    for match in re.finditer(r"<<<DELETE:\s*(.+?)>>>", response):
        changes.append(FileChange(path=match.group(1).strip(), content="", action="delete"))

    # 파일 생성/수정 블록
    for match in re.finditer(
        r"<<<FILE:\s*(.+?)>>>\n(.*?)<<<END FILE>>>", response, re.DOTALL
    ):
        path = match.group(1).strip()
        content = match.group(2)
        # 앞뒤 빈 줄 하나만 제거
        if content.startswith("\n"):
            content = content[1:]
        if content.endswith("\n"):
            content = content[:-1]
        changes.append(FileChange(path=path, content=content, action=""))

    return changes


def classify_changes(target_dir: Path, changes: list[FileChange]) -> list[FileChange]:
    """변경 사항의 action을 create/modify로 분류."""
    for c in changes:
        if c.action == "delete":
            continue
        c.action = "modify" if (target_dir / c.path).exists() else "create"
    return changes


def show_diff(target_dir: Path, changes: list[FileChange]) -> str:
    """변경 사항의 unified diff를 생성."""
    parts = []
    for c in changes:
        if c.action == "delete":
            parts.append(f"\033[91m--- DELETE: {c.path} ---\033[0m")
            continue

        if c.action == "create":
            parts.append(f"\033[92m+++ NEW: {c.path} +++\033[0m")
            for line in c.content.split("\n")[:20]:
                parts.append(f"\033[92m+ {line}\033[0m")
            total = len(c.content.split("\n"))
            if total > 20:
                parts.append(f"\033[90m  ... ({total - 20}줄 더)\033[0m")
            continue

        # modify
        existing = read_file(target_dir, c.path) or ""
        diff = difflib.unified_diff(
            existing.splitlines(keepends=True),
            c.content.splitlines(keepends=True),
            fromfile=f"a/{c.path}",
            tofile=f"b/{c.path}",
            lineterm="",
        )
        diff_lines = list(diff)
        if not diff_lines:
            parts.append(f"\033[90m  {c.path} (변경 없음)\033[0m")
            continue
        for line in diff_lines:
            if line.startswith("+") and not line.startswith("+++"):
                parts.append(f"\033[92m{line}\033[0m")
            elif line.startswith("-") and not line.startswith("---"):
                parts.append(f"\033[91m{line}\033[0m")
            else:
                parts.append(line)

    return "\n".join(parts)


def apply_changes(target_dir: Path, changes: list[FileChange]) -> list[str]:
    """변경 사항을 파일 시스템에 적용."""
    applied = []
    for c in changes:
        fpath = target_dir / c.path
        if c.action == "delete":
            if fpath.exists():
                fpath.unlink()
                applied.append(f"삭제: {c.path}")
            continue
        fpath.parent.mkdir(parents=True, exist_ok=True)
        fpath.write_text(c.content, encoding="utf-8")
        applied.append(f"{'생성' if c.action == 'create' else '수정'}: {c.path}")
    return applied
