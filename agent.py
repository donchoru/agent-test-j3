from __future__ import annotations
import ssl
import logging
from pathlib import Path

import httpx
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from config import config
from file_ops import (
    build_codebase_context,
    parse_llm_response,
    classify_changes,
    FileChange,
)
from prompts import format_system_prompt

logger = logging.getLogger("code-agent")

# SSL 우회 (사내망)
_ssl_ctx = ssl.create_default_context()
_ssl_ctx.check_hostname = False
_ssl_ctx.verify_mode = ssl.CERT_NONE
_ssl_ctx.set_ciphers("DEFAULT:@SECLEVEL=0")
_http_client = httpx.Client(verify=_ssl_ctx)


def create_llm() -> ChatOpenAI:
    return ChatOpenAI(
        base_url=config.LLM_BASE_URL,
        api_key=config.LLM_API_KEY,
        model=config.LLM_MODEL,
        temperature=config.LLM_TEMPERATURE,
        max_tokens=config.LLM_MAX_TOKENS,
        http_client=_http_client,
    )


class CodingAgent:
    def __init__(self, target_dir: Path, ref_dirs: list[Path] | None = None):
        self.target_dir = target_dir
        self.ref_dirs = ref_dirs or []
        self.llm = create_llm()
        self.history: list[dict] = []
        self._codebase_context = ""
        self._ref_context = ""
        self.refresh_context()

    def refresh_context(self):
        """코드베이스를 다시 스캔."""
        self._codebase_context = build_codebase_context(self.target_dir)
        if self.ref_dirs:
            parts = []
            for rd in self.ref_dirs:
                parts.append(build_codebase_context(rd, label=rd.name))
            self._ref_context = "\n".join(parts)
        else:
            self._ref_context = ""
        logger.info("코드베이스 컨텍스트 갱신 완료")

    def _build_messages(self, user_input: str) -> list:
        messages = [
            SystemMessage(content=format_system_prompt(self._codebase_context, self._ref_context))
        ]
        # 대화 이력
        for turn in self.history[-(config.MAX_HISTORY_TURNS * 2):]:
            if turn["role"] == "user":
                messages.append(HumanMessage(content=turn["content"]))
            else:
                messages.append(AIMessage(content=turn["content"]))
        # 현재 입력
        messages.append(HumanMessage(content=user_input))
        return messages

    def chat(self, user_input: str) -> tuple[str, list[FileChange]]:
        """사용자 입력을 처리하고 (응답 텍스트, 파일 변경 목록)을 반환."""
        messages = self._build_messages(user_input)
        resp = self.llm.invoke(messages)
        response_text = resp.content.strip()

        # 이력 저장
        self.history.append({"role": "user", "content": user_input})
        self.history.append({"role": "assistant", "content": response_text})

        # 파일 변경 파싱
        changes = parse_llm_response(response_text)
        changes = classify_changes(self.target_dir, changes)

        return response_text, changes

    def clear_history(self):
        self.history.clear()
