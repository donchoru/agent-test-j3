from __future__ import annotations
import sys
import os
import argparse
import logging
from pathlib import Path

# Windows 콘솔 UTF-8 설정
if sys.platform == "win32":
    os.system("chcp 65001 >nul 2>&1")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from agent import CodingAgent
from file_ops import generate_tree, show_diff, apply_changes
from config import config

logging.basicConfig(level=logging.WARNING)


def main():
    parser = argparse.ArgumentParser(description="로컬 코딩 에이전트")
    parser.add_argument("target_dir", nargs="?", default=".", help="대상 디렉토리 경로")
    parser.add_argument("--ref", nargs="*", default=[], help="참조 디렉토리 경로 (여러 개 가능)")
    args = parser.parse_args()

    target_dir = Path(args.target_dir).resolve()
    if not target_dir.is_dir():
        print(f"오류: '{target_dir}' 디렉토리가 존재하지 않습니다.")
        return

    ref_dirs = []
    for r in args.ref:
        rp = Path(r).resolve()
        if not rp.is_dir():
            print(f"경고: 참조 디렉토리 '{rp}'가 존재하지 않아 무시합니다.")
            continue
        ref_dirs.append(rp)

    print("=" * 55)
    print("  Code Agent — 로컬 코딩 에이전트")
    print(f"  모델: {config.LLM_MODEL}")
    print(f"  대상: {target_dir}")
    if ref_dirs:
        for rd in ref_dirs:
            print(f"  참조: {rd}")
    print("=" * 55)
    print()
    print(generate_tree(target_dir))
    print()
    print("명령어: /tree  /files  /refresh  /clear  quit")
    print("-" * 55)

    agent = CodingAgent(target_dir, ref_dirs=ref_dirs)

    while True:
        try:
            user_input = input("\n[code-agent] > ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "q"):
            break

        # 특수 명령어
        if user_input == "/tree":
            print(generate_tree(target_dir))
            continue
        if user_input == "/files":
            from file_ops import scan_directory
            for f in scan_directory(target_dir):
                print(f"  {f['path']}  ({f['size_kb']}KB)")
            continue
        if user_input == "/refresh":
            agent.refresh_context()
            print("코드베이스 컨텍스트를 갱신했습니다.")
            continue
        if user_input == "/clear":
            agent.clear_history()
            print("대화 이력을 초기화했습니다.")
            continue

        # LLM 호출
        try:
            print("\n생각 중...")
            response_text, changes = agent.chat(user_input)
        except Exception as e:
            print(f"\n오류: {e}")
            continue

        # 응답 출력 (파일 블록 제거하고 설명만)
        display_text = response_text
        for c in changes:
            # 파일 블록을 응답에서 제거해서 설명만 표시
            display_text = display_text.replace(f"<<<FILE: {c.path}>>>", "")
            display_text = display_text.replace(f"<<<DELETE: {c.path}>>>", "")
            display_text = display_text.replace("<<<END FILE>>>", "")
            display_text = display_text.replace(c.content, "")
        display_text = display_text.strip()
        if display_text:
            print(f"\n{display_text}")

        # 파일 변경이 있으면 diff 표시 + 확인
        if changes:
            print(f"\n--- 변경 파일: {len(changes)}개 ---")
            print(show_diff(target_dir, changes))
            print()

            confirm = input("변경 사항을 적용할까요? [y/N] > ").strip().lower()
            if confirm in ("y", "yes"):
                results = apply_changes(target_dir, changes)
                for r in results:
                    print(f"  ✓ {r}")
                agent.refresh_context()
                print("적용 완료.")
            else:
                print("변경 취소.")

    print("\n종료합니다.")


if __name__ == "__main__":
    main()
