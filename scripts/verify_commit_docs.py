#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""커밋 전 문서 검증 — allsteady.github.io(fin-dashboard) docs/ RoadMap · Backlog · History 규칙.

`docs/` 세 문서의 표를 읽어 커밋에 필요한 기록이 빠지지 않았는지 검사한다.
`.githooks/pre-commit` 이 호출하는 `--hook` 모드만 문서를 수정할 수 있고,
`--check`(스테이징 검사)와 `--ci`(커밋 범위 검사)는 읽기 전용이다.

검사 대상은 **스테이징 영역(git diff --cached)** 이며 작업 디렉터리의 미스테이징
변경은 커밋 변경으로 취급하지 않는다. `--ci` 는 커밋(기본 HEAD)과 그 부모 사이의
변경을 검사한다.

동작 순서(6단계)
  Step 1  스테이징 변경과 완료 선언(Docs-Done) 읽기 · ID 형식/중복/누락/History 충돌 검사
  Step 2  RoadMap/Backlog 의 상태=완료 행을 History 로 이동(원본 행 제거, 중복 추가 금지)
  Step 3  계획에 없던 완료 변경(CH-YYYYMMDD-NNN 등)의 History 행 · 요약 · 검증 방법/결과 검사
  Step 4  영향 범위(README·Architecture·DDL) 선언 시 대응 파일의 스테이징 변경 검사
  Step 5  훅이 문서를 고쳤으면 자동 스테이징 없이 중단(부분 스테이징은 덮어쓰지 않고 충돌 안내)
  Step 6  두 번째 실행은 추가 수정 없이 통과. 코드 변경에 완료 선언·History 항목이 없으면 중단
          (순수 docs/ 정리 커밋은 History 요구에서 제외해 무한 반복을 막는다)

사용
  python3 scripts/verify_commit_docs.py --hook      # pre-commit 훅(메시지 없음 — 메시지 의존 검사는 미룸)
  python3 scripts/verify_commit_docs.py --commit-msg .git/COMMIT_EDITMSG   # commit-msg 훅(6단계 전체)
  python3 scripts/verify_commit_docs.py --check     # 스테이징 검사(문서 수정 없음)
  python3 scripts/verify_commit_docs.py --check --msg-file msg.txt  # 메시지까지 포함해 스테이징 검사
  python3 scripts/verify_commit_docs.py --ci        # CI: HEAD 커밋 검사(문서 수정 없음)
  python3 scripts/verify_commit_docs.py --ci --base origin/main

커밋 메시지는 pre-commit 단계에 존재하지 않는다(git이 commit-msg 단계에만 넘긴다). 그래서 표 형식·부분
스테이징·History 필수 항목처럼 메시지가 필요 없는 검사는 pre-commit에서, 완료 선언(Docs-Done)·영향 범위
(Docs-Impact)·기록 없는 코드 커밋 차단은 commit-msg에서 끝낸다. 두 훅이 같은 검증기를 부른다.

종료 코드: 0 통과, 1 규칙 위반으로 커밋 중단, 2 실행 환경/형식 오류로 검증 불가.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime

ROADMAP = "docs/fin-dashboard_RoadMap.md"
BACKLOG = "docs/fin-dashboard_Backlog.md"
HISTORY = "docs/fin-dashboard_History.md"
DOCS = (ROADMAP, BACKLOG, HISTORY)

COLUMNS = {
    ROADMAP: ["ID", "기능·변경 범위", "필요 이유", "완료 기준", "우선순위", "상태", "등록일", "관련 링크"],
    BACKLOG: ["ID", "발견일", "개선 항목", "발생 배경·영향", "완료 기준", "우선순위", "상태", "관련 링크"],
    HISTORY: ["ID", "완료일", "변경 내용", "출처", "검증 방법·결과", "영향 문서", "PR·참고 링크"],
}

STATUS_ALLOWED = {
    ROADMAP: ("계획", "진행", "완료"),
    BACKLOG: ("대기", "진행", "완료"),
}

ID_PATTERNS = {
    "RM": re.compile(r"^RM-[0-9]{3}$"),
    "BL": re.compile(r"^BL-[0-9]{3}$"),
    "CH": re.compile(r"^CH-[0-9]{8}-[0-9]{3}$"),
}

DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
EMPTY_VALUES = {"", "-", "--", "—", "–", "tbd", "todo", "n/a", "(없음)", "없음"}

MARKER_NAME = "fin-dashboard-docs-hook-state.json"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"

IMPACT_ALIASES = {
    "README": "README",
    "ARCHITECTURE": "Architecture",
    "ARCHTECT": "Architecture",
    "DDL": "DDL",
    "SCHEMA": "DDL",
}

IMPACT_FILES = {
    "README": ["readme.md"],
    "Architecture": ["docs/architecture.md", "architecture.md"],
    "DDL": ["schema/"],
}

IMPACT_HINT = {
    "README": "README.md 에 이번 변경의 사용법·동작 차이를 반영한 뒤 `git add README.md`",
    "Architecture": "docs/Architecture.md 에 구조·데이터 경로·디렉터리 변경을 반영한 뒤 `git add docs/Architecture.md`",
    "DDL": "schema/ddl_supabase.md 에 바뀐 읽기 계약(테이블·컬럼·정책)을 반영한 뒤 `git add schema/`",
}

TRAILER_KEYS = ("docs-done", "docs-impact", "docs-verify", "docs-source", "docs-date")
TRAILER_RE = re.compile(r"^(docs-[a-z]+)\s*[:：]\s*(.*)$", re.IGNORECASE)
SEPARATOR_RE = re.compile(r"^:?-{2,}:?$")


class VerifyError(Exception):
    """규칙 위반(커밋 중단)."""

    def __init__(self, step: int, title: str, details: list[str]):
        super().__init__(title)
        self.step = step
        self.title = title
        self.details = details


class EnvError(Exception):
    """검증을 실행할 수 없는 환경/형식 오류."""


# --------------------------------------------------------------------------- git


def git(*args: str, cwd: str | None = None, check: bool = True) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and proc.returncode != 0:
        raise EnvError(f"git {' '.join(args)} 실패: {proc.stderr.strip()}")
    return proc.stdout


def repo_root() -> str:
    try:
        return git("rev-parse", "--show-toplevel").strip()
    except EnvError:
        raise EnvError("git 저장소 안에서 실행해야 합니다.")


def git_path(name: str, root: str) -> str:
    return git("rev-parse", "--git-path", name, cwd=root).strip()


# ------------------------------------------------------------------------- 표 파싱


def split_cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    cells: list[str] = []
    buf = ""
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            buf += "|"
            i += 2
            continue
        if ch == "|":
            cells.append(buf.strip())
            buf = ""
            i += 1
            continue
        buf += ch
        i += 1
    cells.append(buf.strip())
    return cells


def normalize_header(cell: str) -> str:
    return re.sub(r"[\s*`_]", "", cell)


def is_empty(value: str) -> bool:
    return value.strip().lower() in EMPTY_VALUES


class DocTable:
    """ID 열을 가진 마크다운 표 하나를 읽고, 행 삭제·행 추가를 텍스트로 돌려준다."""

    def __init__(self, text: str, path: str):
        self.path = path
        self.text = text
        self.columns = COLUMNS[path]
        self.lines = text.splitlines()
        self.header_index = -1
        self.table_end = len(self.lines)
        self.rows: list[dict[str, str]] = []
        self._parse()

    def _parse(self) -> None:
        expected = [normalize_header(c) for c in self.columns]
        header_at = -1
        for idx, line in enumerate(self.lines):
            if not line.strip().startswith("|"):
                continue
            cells = split_cells(line)
            if cells and normalize_header(cells[0]) == "ID":
                header_at = idx
                break
        if header_at < 0:
            raise EnvError(
                f"{self.path}: `| ID | ... |` 형식의 표를 찾지 못했습니다. "
                f"템플릿 헤더({' | '.join(self.columns)})가 있어야 합니다."
            )
        header_cells = [normalize_header(c) for c in split_cells(self.lines[header_at])]
        if header_cells != expected:
            raise EnvError(
                f"{self.path}: 표 헤더가 템플릿과 다릅니다.\n"
                f"  기대: {' | '.join(self.columns)}\n"
                f"  실제: {' | '.join(split_cells(self.lines[header_at]))}"
            )
        self.header_index = header_at
        idx = header_at + 1
        # 구분선(|---|) 은 선택적으로 허용
        if idx < len(self.lines) and self.lines[idx].strip().startswith("|"):
            cells = split_cells(self.lines[idx])
            if cells and all(SEPARATOR_RE.match(c.replace(" ", "")) for c in cells if c != ""):
                idx += 1
        while idx < len(self.lines) and self.lines[idx].strip().startswith("|"):
            cells = split_cells(self.lines[idx])
            if len(cells) != len(self.columns):
                raise EnvError(
                    f"{self.path} {idx + 1}행: 열 {len(self.columns)}개가 필요한데 {len(cells)}개입니다 "
                    f"— 알 수 없는 완료 범위이므로 검증할 수 없습니다.\n  {self.lines[idx].strip()}"
                )
            row = {col: cells[i] for i, col in enumerate(self.columns)}
            row["_line"] = idx  # type: ignore[assignment]
            self.rows.append(row)
            idx += 1
        self.table_end = idx

    def ids(self) -> list[str]:
        return [row["ID"].strip() for row in self.rows]

    def find(self, work_id: str) -> dict[str, str] | None:
        for row in self.rows:
            if row["ID"].strip() == work_id:
                return row
        return None

    def render(self, removed_lines: set[int], new_rows: list[list[str]]) -> str:
        out: list[str] = []
        for idx, line in enumerate(self.lines):
            if idx == self.table_end and new_rows:
                out.extend(format_row(cells) for cells in new_rows)
            if idx in removed_lines:
                continue
            out.append(line)
        if self.table_end >= len(self.lines) and new_rows:
            out.extend(format_row(cells) for cells in new_rows)
        text = "\n".join(out)
        if not text.endswith("\n"):
            text += "\n"
        return text


def format_row(cells: list[str]) -> str:
    safe = []
    for cell in cells:
        value = " ".join(str(cell).split())
        if is_empty(value):
            value = "—"
        safe.append(value.replace("|", "\\|"))
    return "| " + " | ".join(safe) + " |"


# --------------------------------------------------------------------- 변경 집합


class ChangeSet:
    """검사 대상이 되는 변경 묶음. mode='index'는 스테이징 영역, mode='commit'은 커밋 범위."""

    def __init__(self, root: str, mode: str, base: str | None = None, target: str | None = None):
        self.root = root
        self.mode = mode
        self.base = base or self._default_base()
        self.target = target
        self._files: list[tuple[str, str]] | None = None

    def _default_base(self) -> str:
        if git("rev-parse", "--verify", "HEAD", cwd=self.root, check=False).strip():
            return "HEAD"
        return EMPTY_TREE

    @property
    def label(self) -> str:
        if self.mode == "commit":
            return f"커밋 {self.target} (부모 {self.base})"
        return f"스테이징 영역 ({self.base} 대비)"

    def files(self) -> list[tuple[str, str]]:
        if self._files is None:
            if self.mode == "commit":
                raw = git("diff", "--name-status", "--no-renames", self.base, self.target, cwd=self.root)
            else:
                raw = git("diff", "--cached", "--name-status", "--no-renames", self.base, cwd=self.root)
            files: list[tuple[str, str]] = []
            for line in raw.splitlines():
                if not line.strip():
                    continue
                parts = line.split("\t")
                if len(parts) >= 2:
                    files.append((parts[0].strip()[:1], parts[-1].strip()))
            self._files = files
        return self._files

    def paths(self) -> list[str]:
        return [path for _, path in self.files()]

    def status_map(self) -> dict[str, str]:
        return {path: status for status, path in self.files()}

    def read(self, path: str) -> str | None:
        spec = f"{self.target}:{path}" if self.mode == "commit" else f":{path}"
        proc = subprocess.run(
            ["git", "show", spec],
            cwd=self.root,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            return None
        return proc.stdout

    def read_base(self, path: str) -> str | None:
        proc = subprocess.run(
            ["git", "show", f"{self.base}:{path}"],
            cwd=self.root,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            return None
        return proc.stdout

    def message(self) -> str:
        """커밋 모드에서 검사 대상 커밋의 메시지. 스테이징 모드에는 메시지가 없다(pre-commit 단계)."""
        if self.mode == "commit":
            return git("log", "-1", "--format=%B", self.target, cwd=self.root)
        return ""


def read_message_file(path: str, root: str) -> str:
    candidate = path if os.path.isabs(path) else os.path.join(root, path)
    try:
        with open(candidate, encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError as exc:
        raise EnvError(f"커밋 메시지 파일을 읽지 못했습니다: {path} ({exc})")


# ---------------------------------------------------------------- 메타데이터(트레일러)


def parse_trailers(message: str) -> tuple[dict[str, list[str]], list[str]]:
    found: dict[str, list[str]] = {key: [] for key in TRAILER_KEYS}
    unclear: list[str] = []
    for line in message.splitlines():
        stripped = line.strip()
        if not stripped.lower().startswith("docs-"):
            continue
        match = TRAILER_RE.match(stripped)
        if not match:
            unclear.append(stripped)
            continue
        key = match.group(1).lower()
        value = match.group(2).strip()
        if key not in found:
            unclear.append(stripped)
            continue
        if not value:
            unclear.append(stripped)
            continue
        found[key].append(value)
    return found, unclear


def split_values(values: list[str]) -> list[str]:
    tokens: list[str] = []
    for value in values:
        for token in re.split(r"[,;·/\s]+", value):
            if token.strip():
                tokens.append(token.strip())
    return tokens


def check_id_format(work_id: str) -> str | None:
    for prefix, pattern in ID_PATTERNS.items():
        if work_id.startswith(prefix + "-"):
            if not pattern.match(work_id):
                return (
                    f"ID 형식 오류: `{work_id}` — {prefix} ID는 "
                    + ("`RM-NNN`(예: RM-001)" if prefix == "RM" else
                       "`BL-NNN`(예: BL-001)" if prefix == "BL" else
                       "`CH-YYYYMMDD-NNN`(예: CH-20261216-001)")
                    + " 형식이어야 합니다."
                )
            if prefix == "CH":
                try:
                    datetime.strptime(work_id[3:11], "%Y%m%d")
                except ValueError:
                    return f"ID 형식 오류: `{work_id}` — 날짜 부분이 실제 달력 날짜가 아닙니다."
            return None
    return (
        f"ID 형식 오류: `{work_id}` — RM-NNN · BL-NNN · CH-YYYYMMDD-NNN 중 하나여야 합니다."
    )


# ------------------------------------------------------------------------ 검사


class Verifier:
    def __init__(self, changes: ChangeSet, message: str | None, *, hook: bool, write: bool):
        self.changes = changes
        self.hook = hook
        self.write = write
        # 커밋 메시지는 pre-commit 단계에 존재하지 않는다(git이 commit-msg 단계에만 넘겨 준다).
        # 메시지가 없으면 메시지 의존 검사는 commit-msg 단계로 미룬다.
        self.has_message = message is not None
        self.trailers, self.unclear = parse_trailers(message or "")
        self.declared = split_values(self.trailers["docs-done"])
        self.impact_tokens = split_values(self.trailers["docs-impact"])
        self.verify_text = self.trailers["docs-verify"][0] if self.trailers["docs-verify"] else ""
        self.source_text = self.trailers["docs-source"][0] if self.trailers["docs-source"] else ""
        self.date_text = self.trailers["docs-date"][0] if self.trailers["docs-date"] else ""
        self.notes: list[str] = []
        self.deferred: list[str] = []
        self.modified: dict[str, str] = {}
        self.roadmap: DocTable | None = None
        self.backlog: DocTable | None = None
        self.history: DocTable | None = None
        self.history_target_ids: set[str] = set()
        self.history_base_ids: set[str] = set()
        self.new_history_rows: list[dict[str, str]] = []

    # -- 공통 --------------------------------------------------------------

    def load_docs(self) -> bool:
        """세 문서를 읽는다. 문서 체계가 없는 저장소면 False."""
        texts = {path: self.changes.read(path) for path in DOCS}
        present = {path: text for path, text in texts.items() if text is not None}
        if not present:
            base_present = any(self.changes.read_base(path) is not None for path in DOCS)
            if base_present:
                raise VerifyError(1, "문서 체계 파일이 삭제되었습니다", [
                    "RoadMap·Backlog·History 세 문서가 모두 이번 변경에서 사라졌습니다.",
                    "문서 체계를 유지하려면 행을 옮기거나 내용을 갱신한 상태로 다시 스테이징하세요.",
                ])
            self.notes.append(
                "docs/ 문서 체계가 아직 없는 저장소입니다 — 문서 검증을 건너뜁니다. "
                f"({', '.join(DOCS)} 를 추가하면 다음 커밋부터 검사합니다)"
            )
            return False
        missing = [path for path in DOCS if path not in present]
        if missing:
            raise VerifyError(1, "docs/ 문서가 일부만 있습니다", [
                "다음 문서가 스테이징 영역에 없습니다: " + ", ".join(missing),
                "세 문서(RoadMap·Backlog·History)를 모두 추적 대상으로 두고 다시 스테이징하세요.",
            ])
        self.roadmap = DocTable(texts[ROADMAP] or "", ROADMAP)
        self.backlog = DocTable(texts[BACKLOG] or "", BACKLOG)
        self.history = DocTable(texts[HISTORY] or "", HISTORY)
        self.history_target_ids = set(self.history.ids())
        base_text = self.changes.read_base(HISTORY)
        if base_text:
            self.history_base_ids = set(DocTable(base_text, HISTORY).ids())
        self._check_table_integrity()
        self._collect_new_history_rows()
        return True

    def _check_table_integrity(self) -> None:
        problems: list[str] = []
        seen: dict[str, str] = {}
        for table, statuses, named in (
            (self.roadmap, STATUS_ALLOWED[ROADMAP], ROADMAP),
            (self.backlog, STATUS_ALLOWED[BACKLOG], BACKLOG),
        ):
            assert table is not None
            for row in table.rows:
                work_id = row["ID"].strip()
                problem = check_id_format(work_id)
                if problem:
                    problems.append(f"{named}: {problem}")
                if work_id in seen:
                    problems.append(f"ID 중복: `{work_id}` 가 {seen[work_id]} 와 {named} 에 모두 있습니다.")
                else:
                    seen[work_id] = named
                status = row["상태"].strip()
                if status not in statuses:
                    problems.append(
                        f"{named}: `{work_id}` 상태 `{status}` — 허용 값은 {' · '.join(statuses)} 입니다."
                    )
        history_ids = self.history.ids()
        duplicates = {work_id for work_id in history_ids if history_ids.count(work_id) > 1}
        for work_id in sorted(duplicates):
            problems.append(f"{HISTORY}: ID 중복 `{work_id}` — History 한 행만 남기세요.")
        for work_id in history_ids:
            problem = check_id_format(work_id.strip())
            if problem:
                problems.append(f"{HISTORY}: {problem}")
        if problems:
            raise VerifyError(1, "문서 표 형식이 템플릿과 맞지 않습니다", problems)

    def _declared_in_head_message(self, work_id: str) -> bool:
        """HEAD 커밋 메시지에도 같은 완료 선언이 있는지(amend로 메시지만 고친 경우)."""
        if self.changes.mode != "index":
            return False
        try:
            head_message = git("log", "-1", "--format=%B", "HEAD", cwd=self.changes.root)
        except EnvError:
            return False
        trailers, _ = parse_trailers(head_message)
        return work_id in split_values(trailers["docs-done"])

    def _collect_new_history_rows(self) -> None:
        assert self.history is not None
        for row in self.history.rows:
            work_id = row["ID"].strip()
            if work_id in self.history_base_ids:
                continue
            self.new_history_rows.append(row)

    def _row_owner(self, work_id: str) -> tuple[DocTable, dict[str, str]] | None:
        for table in (self.roadmap, self.backlog):
            assert table is not None
            row = table.find(work_id)
            if row is not None:
                return table, row
        return None

    # -- Step 1 ------------------------------------------------------------

    def step1(self) -> None:
        if not self.has_message:
            self.deferred.append("완료 선언(Docs-Done) 확인")
            return
        problems: list[str] = []
        for line in self.unclear:
            problems.append(f"불명확한 메타데이터 줄: `{line}` — `Docs-키: 값` 형식으로 적으세요.")
        if len(self.declared) != len(set(self.declared)):
            duplicates = sorted({work_id for work_id in self.declared if self.declared.count(work_id) > 1})
            problems.append("완료 선언(Docs-Done)에 같은 ID가 두 번 있습니다: " + ", ".join(duplicates))
        for work_id in self.declared:
            problem = check_id_format(work_id)
            if problem:
                problems.append(problem)
        if problems:
            raise VerifyError(1, "완료 선언을 읽을 수 없습니다", problems)

        problems = []
        for work_id in self.declared:
            if work_id in self.history_base_ids:
                if self._declared_in_head_message(work_id):
                    self.notes.append(
                        f"`{work_id}` 는 HEAD 커밋에도 완료 선언이 있어 이미 기록된 같은 작업으로 봅니다(amend)."
                    )
                    continue
                problems.append(
                    f"`{work_id}` 는 이미 History에 완료 기록이 있습니다 — 같은 ID로 다시 완료 선언할 수 없습니다. "
                    "새 작업이면 다음 번호(RM/BL)나 새 CH ID를 쓰세요."
                )
                continue
            if work_id in self.history_target_ids:
                continue  # 이번 커밋에서 History로 옮기는 완료 기록
            owner = self._row_owner(work_id)
            if owner is None:
                problems.append(
                    f"`{work_id}` 의 행을 RoadMap·Backlog·History 어디에서도 찾지 못했습니다 "
                    "— 선언한 ID의 행이 스테이징되어 있는지 확인하세요."
                )
                continue
            table, row = owner
            if row["상태"].strip() != "완료":
                problems.append(
                    f"`{work_id}` 를 완료로 선언했지만 {table.path} 의 상태가 "
                    f"`{row['상태'].strip()}` 입니다 — 상태를 `완료`로 바꾸고 완료 기준을 채운 뒤 다시 스테이징하세요."
                )
        if problems:
            raise VerifyError(1, "완료 선언과 문서 상태가 맞지 않습니다", problems)
        self.notes.append(f"완료 선언 {len(self.declared)}건: " + (", ".join(self.declared) if self.declared else "없음"))

    # -- Step 2 ------------------------------------------------------------

    def step2(self) -> None:
        assert self.roadmap is not None and self.backlog is not None and self.history is not None
        completed: list[tuple[DocTable, dict[str, str]]] = []
        for table, statuses in ((self.roadmap, STATUS_ALLOWED[ROADMAP]), (self.backlog, STATUS_ALLOWED[BACKLOG])):
            for row in table.rows:
                if row["상태"].strip() == statuses[-1]:
                    completed.append((table, row))
        if not completed:
            return
        if not self.has_message:
            self.deferred.append(
                "완료 행 이동(" + ", ".join(row["ID"].strip() for _, row in completed) + ")"
            )
            return

        problems: list[str] = []
        pending: list[tuple[DocTable, dict[str, str], list[str], set[int]]] = []
        for table, row in completed:
            work_id = row["ID"].strip()
            removed = {int(row["_line"])}  # type: ignore[arg-type]
            if work_id in self.history_target_ids:
                # 이미 History에 같은 ID가 있다 → 원본 행만 제거, 중복 추가 금지
                pending.append((table, row, [], removed))
                self.notes.append(f"`{work_id}` 는 이미 History에 있어 원본 행만 제거합니다(중복 추가 없음).")
                continue
            if work_id not in self.declared:
                problems.append(
                    f"{table.path}: `{work_id}` 가 상태 `완료` 인데 완료 선언(Docs-Done)에 없습니다.\n"
                    f"    · 완료 범위를 확정할 수 없어 History 행을 자동 생성하지 않았습니다.\n"
                    f"    · 커밋 메시지에 `Docs-Done: {work_id}` 와 `Docs-Verify: <검증 방법·결과>` 를 적고 다시 실행하거나,\n"
                    f"    · History에 행을 직접 추가하고 원본 행을 지운 뒤 다시 스테이징하세요."
                )
                continue
            summary = row.get("기능·변경 범위") or row.get("개선 항목") or ""
            verify = self.verify_text
            missing = []
            if is_empty(summary):
                missing.append("변경 범위(행의 기능·변경 범위/개선 항목 칸)")
            if is_empty(verify):
                missing.append("검증 방법·결과(`Docs-Verify: ...` 메타데이터)")
            if missing:
                problems.append(
                    f"{table.path}: `{work_id}` 완료 범위를 명시할 수 없습니다 — 다음이 비어 있습니다: "
                    + ", ".join(missing)
                    + "\n    · History 행을 자동 생성하지 않았습니다. 커밋 메시지에 값을 채우거나 History에 직접 행을 추가하세요."
                )
                continue
            source = self.source_text or row.get("관련 링크", "")
            if is_empty(source):
                source = f"{table.path.split('/')[-1]} 등록 항목"
                self.notes.append(f"`{work_id}` 출처가 비어 있어 등록 문서로 채웠습니다(`Docs-Source`로 지정 가능).")
            link = row.get("관련 링크", "")
            if is_empty(link):
                link = "(커밋 예정)"
            cells = [
                work_id,
                self.completion_date(),
                summary,
                source,
                verify,
                self.impact_text(),
                link,
            ]
            pending.append((table, row, cells, removed))

        if problems:
            raise VerifyError(2, "완료 행을 History로 옮기지 못했습니다", problems)

        if not pending:
            return

        roadmap_removed: set[int] = set()
        backlog_removed: set[int] = set()
        new_rows: list[list[str]] = []
        for table, row, cells, removed in pending:
            if table is self.roadmap:
                roadmap_removed |= removed
            else:
                backlog_removed |= removed
            if cells:
                new_rows.append(cells)
            self.notes.append(f"`{row['ID'].strip()}` → History 이동 ({table.path} 원본 행 제거)")
        if new_rows:
            self.modified[HISTORY] = self.history.render(set(), new_rows)
        if roadmap_removed:
            self.modified[ROADMAP] = self.roadmap.render(roadmap_removed, [])
        if backlog_removed:
            self.modified[BACKLOG] = self.backlog.render(backlog_removed, [])

    def completion_date(self) -> str:
        if self.date_text:
            if not DATE_RE.match(self.date_text):
                raise VerifyError(2, "완료일 형식이 잘못되었습니다", [
                    f"`Docs-Date: {self.date_text}` — `YYYY-MM-DD` 형식으로 적으세요."
                ])
            return self.date_text
        return datetime.now().strftime("%Y-%m-%d")

    def impact_text(self) -> str:
        names = self.impact_names(strict=False)
        if not names:
            return "—"
        parts = []
        for name in names:
            parts.extend(IMPACT_FILES[name])
        return ", ".join(parts)

    def impact_names(self, strict: bool = True) -> list[str]:
        names: list[str] = []
        unknown: list[str] = []
        for token in self.impact_tokens:
            key = token.strip().upper()
            if key in IMPACT_ALIASES:
                name = IMPACT_ALIASES[key]
                if name not in names:
                    names.append(name)
            else:
                unknown.append(token)
        if unknown and strict:
            raise VerifyError(4, "영향 범위 선언을 읽을 수 없습니다", [
                "알 수 없는 영향 범위: " + ", ".join(f"`{token}`" for token in unknown),
                "`Docs-Impact:` 에 README · Architecture · DDL 중 필요한 것만 적으세요.",
            ])
        return names

    # -- Step 3 ------------------------------------------------------------

    def step3(self) -> None:
        """이번 커밋에서 새로 들어가는 History 행(파일 + Step 2 생성분)의 필수 항목을 검사한다."""
        problems: list[str] = []
        for cells in self._projected_history_rows():
            work_id = cells[0]
            date = cells[1]
            if not DATE_RE.match(date):
                problems.append(f"{HISTORY}: `{work_id}` 완료일 `{date}` — `YYYY-MM-DD` 형식이어야 합니다.")
            else:
                try:
                    datetime.strptime(date, "%Y-%m-%d")
                except ValueError:
                    problems.append(f"{HISTORY}: `{work_id}` 완료일 `{date}` 가 실제 달력 날짜가 아닙니다.")
            for index, column in ((2, "변경 내용"), (4, "검증 방법·결과")):
                if is_empty(cells[index]):
                    problems.append(
                        f"{HISTORY}: `{work_id}` 의 `{column}` 이 비어 있습니다 — History 행에는 요약과 검증 결과가 모두 필요합니다."
                    )
            if is_empty(cells[3]):
                self.notes.append(f"`{work_id}` 의 출처 칸이 비어 있습니다(권장: 변경의 근거 커밋·문서).")
            if is_empty(cells[5]):
                self.notes.append(f"`{work_id}` 의 영향 문서 칸이 비어 있습니다.")
        if problems:
            raise VerifyError(3, "History 행의 필수 항목이 비었습니다", problems)

    def _projected_history_rows(self) -> list[list[str]]:
        """이번 커밋으로 새로 들어가는 History 행(기존 파일의 신규 행 + Step 2 자동 생성분)."""
        assert self.history is not None
        columns = COLUMNS[HISTORY]
        collected: dict[str, list[str]] = {}
        text = self.modified.get(HISTORY)
        source = DocTable(text, HISTORY) if text else self.history
        for row in source.rows:
            work_id = row["ID"].strip()
            if work_id in self.history_base_ids:
                continue
            collected.setdefault(work_id, [row.get(col, "") for col in columns])
        return list(collected.values())

    # -- Step 4 ------------------------------------------------------------

    def step4(self) -> None:
        if not self.has_message:
            return
        names = self.impact_names()
        if not names:
            return
        statuses = self.changes.status_map()
        touched = [path for path, status in statuses.items() if status in ("A", "M", "C", "R")]
        problems: list[str] = []
        for name in names:
            if not self._impact_satisfied(name, touched):
                problems.append(
                    f"영향 범위 `{name}` 를 선언했지만 대응 파일의 스테이징 변경이 없습니다.\n"
                    f"    · 확인한 경로: {', '.join(IMPACT_FILES[name])}\n"
                    f"    · 보완: {IMPACT_HINT[name]}"
                )
        if problems:
            raise VerifyError(4, "영향 범위에 선언한 문서가 스테이징되지 않았습니다", problems)
        self.notes.append("영향 범위 확인: " + ", ".join(names))

    def _impact_satisfied(self, name: str, touched: list[str]) -> bool:
        if name == "DDL":
            return any(path.startswith("schema/") for path in touched)
        return any(path.strip().lower() in IMPACT_FILES[name] for path in touched)

    # -- Step 5 ------------------------------------------------------------

    def step5(self) -> None:
        if not self.modified:
            return
        if not self.write:
            raise VerifyError(5, "문서를 옮겨야 합니다(이 모드는 문서를 수정하지 않습니다)", [
                "다음 문서를 수정해야 통과합니다: " + ", ".join(sorted(self.modified)),
                "`python3 scripts/verify_commit_docs.py --hook` 로 실행하거나 문서를 직접 수정한 뒤 다시 스테이징하세요.",
            ])
        for path, text in self.modified.items():
            target = os.path.join(self.changes.root, path)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8") as handle:
                handle.write(text)
        save_marker(self.changes, self.modified)
        raise VerifyError(5, "훅이 문서를 수정했습니다 — 자동 스테이징하지 않았습니다", [
            "수정된 파일: " + ", ".join(sorted(self.modified)),
            "확인: `git diff " + " ".join(sorted(self.modified)) + "`",
            "다음 단계: `git add " + " ".join(sorted(self.modified)) + "` 후 `git commit` 을 다시 실행하세요.",
            "두 번째 실행에서는 문서 이동이 이미 끝나 있어 추가 수정 없이 통과합니다.",
        ])

    # -- Step 6 ------------------------------------------------------------

    def step6(self) -> None:
        assert self.roadmap is not None and self.backlog is not None
        if not self.has_message:
            self.deferred.append("완료 행·기록 확인")
            return
        completed = [
            row["ID"].strip()
            for table, status in ((self.roadmap, "완료"), (self.backlog, "완료"))
            for row in table.rows
            if row["상태"].strip() == status
        ]
        if completed:
            raise VerifyError(6, "완료 행이 아직 History로 옮겨지지 않았습니다", [
                "상태가 `완료` 인 행: " + ", ".join(completed),
                "`python3 scripts/verify_commit_docs.py --hook` 로 이동한 뒤 스테이징하거나, History에 직접 옮기세요.",
            ])
        code_paths = [path for path in self.changes.paths() if not path.startswith("docs/")]
        if not code_paths:
            self.notes.append(
                "docs/ 만 바뀐 커밋입니다 — History 추가 요구를 적용하지 않습니다(문서 정리 커밋의 반복 중단 방지)."
            )
            return
        if not self.has_message:
            self.deferred.append(f"코드 변경 {len(code_paths)}건의 기록 확인")
            return
        new_rows = [row for row in self._projected_history_rows()]
        if self.declared or new_rows:
            self.notes.append(
                f"코드 변경 {len(code_paths)}건 · History 신규 {len(new_rows)}행 · 완료 선언 {len(self.declared)}건"
            )
            return
        raise VerifyError(6, "코드가 바뀌었는데 History 항목도 완료 선언도 없습니다", [
            "코드 변경: " + ", ".join(sorted(code_paths)[:8]) + (" 외" if len(code_paths) > 8 else ""),
            f"{HISTORY} 에 이번 변경의 행(CH-YYYYMMDD-NNN)을 추가하거나, 커밋 메시지에 `Docs-Done` 과 `Docs-Verify` 를 적으세요.",
            f"기준: `{HISTORY}` 형식 `| ID | 완료일 | 변경 내용 | 출처 | 검증 방법·결과 | 영향 문서 | PR·참고 링크 |`",
        ])

    # -- 실행 --------------------------------------------------------------

    def run(self) -> int:
        try:
            if not self.load_docs():
                return 0
            self.step1()
            self.step2()
            self.step3()
            self.step4()
            self.step5()
            self.step6()
        except VerifyError as exc:
            clear_marker_if_done(self.changes, exc.step)
            report_failure(self.changes, exc, self.notes)
            return 1
        clear_marker(self.changes)
        report_success(self.changes, self.notes, self.deferred)
        return 0


# ------------------------------------------------------------------ 상태 파일


def marker_path(changes: ChangeSet) -> str:
    raw = git_path(MARKER_NAME, changes.root)
    return raw if os.path.isabs(raw) else os.path.join(changes.root, raw)


def save_marker(changes: ChangeSet, written: dict[str, str]) -> None:
    payload = {
        "written": {path: hashlib.sha256(text.encode("utf-8")).hexdigest() for path, text in written.items()},
        "index": {
            path: hashlib.sha256((changes.read(path) or "").encode("utf-8")).hexdigest() for path in written
        },
        "at": datetime.now().isoformat(timespec="seconds"),
    }
    try:
        with open(marker_path(changes), "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
    except OSError:
        pass


def load_marker(changes: ChangeSet) -> dict | None:
    try:
        with open(marker_path(changes), encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def clear_marker(changes: ChangeSet) -> None:
    try:
        os.remove(marker_path(changes))
    except OSError:
        pass


def clear_marker_if_done(changes: ChangeSet, step: int) -> None:
    if step == 5:
        return  # 훅이 남긴 수정 대기 상태를 유지한다
    clear_marker(changes)


def worktree_text(root: str, path: str) -> str | None:
    full = os.path.join(root, path)
    if not os.path.exists(full):
        return None
    with open(full, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def check_partial_staging(changes: ChangeSet) -> list[str]:
    """스테이징된 문서와 작업 디렉터리 문서가 다른 경우(부분 스테이징)를 찾는다."""
    if changes.mode != "index":
        return []
    marker = load_marker(changes) or {}
    expected = marker.get("index", {})
    written = marker.get("written", {})
    conflicts: list[str] = []
    pending: list[str] = []
    for path in DOCS:
        index_text = changes.read(path)
        disk_text = worktree_text(changes.root, path)
        if index_text is None:
            if disk_text is not None:
                conflicts.append(
                    f"{path}: 작업 디렉터리에만 있고 스테이징되지 않았습니다 — `git add {path}`"
                )
            continue
        if disk_text is None:
            conflicts.append(f"{path}: 스테이징된 파일이 작업 디렉터리에서 삭제되었습니다 — 복구하거나 삭제를 스테이징하세요.")
            continue
        if disk_text == index_text:
            continue
        index_hash = hashlib.sha256(index_text.encode("utf-8")).hexdigest()
        disk_hash = hashlib.sha256(disk_text.encode("utf-8")).hexdigest()
        if expected.get(path) == index_hash and written.get(path) == disk_hash:
            pending.append(path)
            continue
        conflicts.append(
            f"{path}: 스테이징된 내용과 작업 디렉터리 내용이 다릅니다(부분 스테이징).\n"
            f"    · 스테이징: `git show :{path}` / 작업 트리: `{path}`\n"
            f"    · 해결: 작업 트리 내용을 반영하려면 `git add {path}`, 되돌리려면 `git restore --staged --worktree {path}`"
        )
    if pending and not conflicts:
        raise VerifyError(5, "훅이 수정한 문서가 아직 스테이징되지 않았습니다", [
            "다음 파일을 확인하고 스테이징한 뒤 커밋을 다시 실행하세요: " + ", ".join(pending),
            "확인: `git diff " + " ".join(pending) + "`",
            "다음 단계: `git add " + " ".join(pending) + "` 후 `git commit` 재실행",
        ])
    return conflicts


# ------------------------------------------------------------------------ 출력


def report_failure(changes: ChangeSet, exc: VerifyError, notes: list[str] | None = None) -> None:
    print()
    print("=" * 68)
    print(f"✗ 커밋 중단 — Step {exc.step}: {exc.title}")
    print("=" * 68)
    for detail in exc.details:
        for line in detail.splitlines():
            print(("  " + line) if not line.startswith("    ") else line)
    if notes:
        print("  참고(이번 실행에서 확인한 것):")
        for note in notes:
            print(f"    · {note}")
    print("-" * 68)
    print(f"  검사 대상: {changes.label}")
    print("  규칙: docs/fin-dashboard_RoadMap.md · Backlog.md · History.md")
    print()


def report_success(changes: ChangeSet, notes: list[str], deferred: list[str] | None = None) -> None:
    print()
    print(f"✓ 문서 검증 통과 ({changes.label})")
    for note in notes:
        print(f"  · {note}")
    if deferred:
        print(f"  · 커밋 메시지가 필요한 검사 {len(deferred)}건은 commit-msg 단계에서 확인합니다: " + ", ".join(deferred))
    print()


def main(argv: list[str] | None = None) -> int:
    changes: ChangeSet | None = None
    parser = argparse.ArgumentParser(
        description="커밋 전 문서 검증(docs/ RoadMap·Backlog·History). 문서를 수정하지 않는 모드로 CI에서 우회 커밋을 검사할 수 있습니다."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--hook", action="store_true", help="pre-commit 훅 모드(기본값, 문서 수정 가능)")
    mode.add_argument("--check", action="store_true", help="스테이징 영역 검사(읽기 전용)")
    mode.add_argument("--ci", action="store_true", help="커밋 범위 검사(읽기 전용, 기본 HEAD)")
    parser.add_argument("--base", dest="base", help="--ci 기준 커밋(기본: 검사 대상의 부모)")
    parser.add_argument("--rev", dest="rev", default="HEAD", help="--ci 검사 대상 커밋(기본: HEAD)")
    parser.add_argument(
        "--msg-file",
        "--commit-msg",
        dest="msg_file",
        help="커밋 메시지 파일(commit-msg 훅의 $1). 주면 메시지 의존 검사까지 수행한다.",
    )
    parser.add_argument("--quiet", action="store_true", help="통과 시 출력 최소화")
    args = parser.parse_args(argv)

    hook_mode = not (args.check or args.ci)
    try:
        root = repo_root()
        message: str | None = None
        if args.ci:
            target = args.rev or "HEAD"
            base = args.base
            if not base:
                candidates = git("rev-list", "--parents", "-n", "1", target, cwd=root).split()
                base = candidates[1] if len(candidates) > 1 else EMPTY_TREE
            changes = ChangeSet(root, "commit", base=base, target=target)
            message = changes.message()
        else:
            changes = ChangeSet(root, "index")
            if args.msg_file:
                message = read_message_file(args.msg_file, root)
        if hook_mode:
            conflicts = check_partial_staging(changes)
            if conflicts:
                raise VerifyError(5, "부분 스테이징 충돌 — 문서를 덮어쓰지 않고 중단합니다", conflicts)
        verifier = Verifier(changes, message, hook=hook_mode, write=hook_mode)
        return verifier.run()
    except VerifyError as exc:
        report_failure(changes if changes is not None else ChangeSet(repo_root(), "index"), exc)
        return 1
    except EnvError as exc:
        print()
        print("=" * 68)
        print("✗ 문서 검증을 실행할 수 없습니다 (커밋 중단)")
        print("=" * 68)
        for line in str(exc).splitlines():
            print("  " + line)
        print("  해결: 문서 형식을 고친 뒤 다시 커밋하거나, 급하면 `git commit --no-verify`로 우회하고 CI 검사를 받으세요.")
        print()
        return 2


if __name__ == "__main__":
    sys.exit(main())
