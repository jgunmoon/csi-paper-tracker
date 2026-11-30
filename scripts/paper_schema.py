"""Shared schema for papers/<arxiv-id>.md files.

Used by validate_papers.py (checks) and gen_pages.py (site build), so the rubric
and tag vocabulary live in one place. Keep in sync with
.claude/skills/csi-paper-review/SKILL.md (rubric table).
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PAPERS_DIR = ROOT / "papers"
EXCLUDED_FILE = ROOT / "config" / "excluded.yaml"
AGENDA_DIR = ROOT / "config" / "ran1_agenda"
TDOCS_DIR = ROOT / "tdocs"

# tdocs/<RAN1_meeting>/<agenda id>.md : one RAN1 meeting x agenda item summary
TDOC_REQUIRED = ["meeting", "agenda", "title", "headline", "release", "venue", "status", "history",
                 "tdoc_count", "sources", "reviewed"]
TDOC_STATUS = {"final", "provisional"}
TDOC_SECTIONS = ["지금까지의 합의 흐름", "합의 사항", "남은 쟁점", "업체별 주요 제안", "평가 결과", "우리 업무 관점 코멘트"]

# Rubric item -> max points (total 100).
RUBRIC = {
    "standard": 15,
    "venue": 10,
    "channel": 15,
    "assumptions": 15,
    "baselines": 10,
    "reproducibility": 5,
    "complexity": 10,
    "industry": 5,
    "tr38843": 15,
}
# "standard" (3GPP relevance) may only take these values; see SKILL.md rubric.
STANDARD_LEVELS = {15, 11, 7}  # 0 = not cellular -> not summarised at all
RUBRIC_LABELS = {
    "standard": "3GPP 관련성",
    "venue": "게재처",
    "channel": "채널 모델",
    "assumptions": "가정 현실성",
    "baselines": "Baseline 공정성",
    "reproducibility": "재현성",
    "complexity": "복잡도 분석",
    "industry": "산업체 저자",
    "tr38843": "TR 38.843 준수",
}

# Each paper needs at least one tag from every group.
# topic: compression = CSI 압축·피드백, prediction = 시간축 CSI 예측,
#        acquisition = CSI 획득 (채널 추정·sounding·SRS/CSI-RS 설계·채널 지도 등)
TAG_GROUPS = {
    "topic": {"compression", "prediction", "acquisition"},
    "method": {"AI", "non-AI"},
    "system": {"NR", "6G"},
}
ALL_TAGS = set().union(*TAG_GROUPS.values())
TAG_ORDER = ["compression", "prediction", "acquisition", "AI", "non-AI", "NR", "6G"]  # display order

REQUIRED = [
    "arxiv_id", "title", "authors", "affiliation", "venue", "date", "link", "tags",
    "read_level", "reviewed", "score", "score_breakdown",
    "metrics", "channel_model", "compression_ratio", "headline_result",
    "ran1_meeting", "ran1_agenda",
]
READ_LEVELS = {"full", "abstract-only"}
SECTIONS = [
    "Key idea",
    "System model",
    "Simulation setup",
    "Results (baseline 대비)",
    "Limitations",
    "우리 업무 관점 코멘트",
]
ARXIV_ID = re.compile(r"^\d{4}\.\d{4,5}$")

_FM = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.S)


def split_front_matter(text: str) -> tuple[dict, str]:
    m = _FM.match(text)
    if not m:
        raise ValueError("missing YAML front matter (--- ... ---)")
    meta = yaml.safe_load(m.group(1)) or {}
    if not isinstance(meta, dict):
        raise ValueError("front matter is not a mapping")
    return meta, m.group(2)


def paper_files(papers_dir: Path = PAPERS_DIR) -> list[Path]:
    return sorted(p for p in papers_dir.glob("*.md") if not p.name.startswith("_"))


def load_papers(papers_dir: Path = PAPERS_DIR) -> list[tuple[Path, dict, str]]:
    out = []
    for path in paper_files(papers_dir):
        meta, body = split_front_matter(path.read_text(encoding="utf-8"))
        out.append((path, meta, body))
    return out


def load_excluded(path: Path = EXCLUDED_FILE) -> dict[str, dict]:
    """Return {arxiv_id: entry} from config/excluded.yaml (empty if the file is missing).

    Raises ValueError on a malformed file so a typo can't silently disable exclusions.
    """
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    entries = data.get("excluded") or []
    if not isinstance(entries, list):
        raise ValueError(f"{path.name}: 'excluded' must be a list")
    out: dict[str, dict] = {}
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict) or "id" not in entry:
            raise ValueError(f"{path.name}: entry {i} needs an 'id'")
        aid = str(entry["id"]).strip()
        if not ARXIV_ID.match(aid):
            raise ValueError(f"{path.name}: entry {i} id '{aid}' is not like 2611.01234 (no version suffix)")
        if not str(entry.get("reason", "")).strip():
            raise ValueError(f"{path.name}: entry {i} ({aid}) needs a 'reason'")
        if aid in out:
            raise ValueError(f"{path.name}: {aid} is listed twice")
        out[aid] = entry
    return out


def load_agendas(agenda_dir: Path = AGENDA_DIR) -> dict[str, dict[str, dict]]:
    """Return {meeting: {item_id: item}} from config/ran1_agenda/RAN1_*.json snapshots."""
    import json

    out: dict[str, dict[str, dict]] = {}
    for path in sorted(agenda_dir.glob("RAN1_*.json")):
        snap = json.loads(path.read_text(encoding="utf-8"))
        out[snap["meeting"]] = {it["id"]: it for it in snap.get("items", [])}
    return out


def agenda_short(item: dict, limit: int = 48) -> str:
    """Compact label for buttons/tables, e.g. '9.1.1 CSI spatial/frequency compression…'."""
    title = item.get("title", "")
    if len(title) > limit:
        title = title[: limit - 1].rstrip() + "…"
    return f"{item['id']} {title}"


def tdoc_files(tdocs_dir: Path = TDOCS_DIR) -> list[Path]:
    return sorted(p for p in tdocs_dir.glob("*/*.md") if not p.name.startswith("_"))


def load_tdocs(tdocs_dir: Path = TDOCS_DIR) -> list[tuple[Path, dict, str]]:
    return [(p, *split_front_matter(p.read_text(encoding="utf-8"))) for p in tdoc_files(tdocs_dir)]


def tdoc_page_path(meeting: str, agenda_id: str) -> str:
    """Site path of a tdoc summary, e.g. ('RAN1#127', '9.1.1') -> 'tdocs/RAN1_127/9.1.1.md'."""
    return f"tdocs/{meeting.replace('#', '_')}/{agenda_id}.md"


def section_lines(body: str, heading: str) -> list[str]:
    """Lines of a '## <heading>' section, up to the next '## ' heading."""
    out, inside = [], False
    for line in body.splitlines():
        if line.startswith("## "):
            if inside:
                break
            inside = line[3:].strip() == heading
        elif inside:
            out.append(line)
    return out


# '**RAN1#127 안건 대응: 9.1.1 (Case 0 …).** ' — the agenda is shown separately on the site.
_AGENDA_LEAD = re.compile(r"^\*\*([^*]*안건 대응[^*]*)\*\*\s*")
TAKEAWAY_SECTION = "우리 업무 관점 코멘트"


def takeaway(body: str) -> str:
    """One-line conclusion of a paper: the first bullet of '우리 업무 관점 코멘트'
    (continuation lines joined), without its bold 'RAN1#… 안건 대응: …' lead.
    Returns '' when the section has no bullet."""
    bullet: list[str] = []
    for line in section_lines(body, TAKEAWAY_SECTION):
        if line.startswith("- "):
            if bullet:
                break
            bullet.append(line[2:].strip())
        elif bullet:
            if not line.strip() or line.lstrip().startswith(("- ", "* ")):
                break
            bullet.append(line.strip())
    text = " ".join(bullet).strip()
    rest = _AGENDA_LEAD.sub("", text).strip()
    if rest:
        return rest
    m = _AGENDA_LEAD.match(text)  # bullet is only the bold lead
    return m.group(1).strip().rstrip(".") if m else text


def first_sentence(text: str) -> str:
    """First Korean sentence ('…다.'), for tight table cells."""
    return re.split(r"(?<=다\.)\s+", text.strip(), maxsplit=1)[0]


def plain(text: str) -> str:
    """Drop inline Markdown emphasis/code markers for use inside raw HTML."""
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    return re.sub(r"`([^`]*)`", r"\1", text)


def score_reasons(body: str) -> dict[str, str]:
    """{rubric label: 'n/max'} from the '## 점수 근거' table."""
    out = {}
    for line in section_lines(body, "점수 근거"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and re.fullmatch(r"\d+(\.\d+)?/\d+", cells[1]):
            out[cells[0]] = cells[1]
    return out


# Values not confirmed in the paper's text are written with these phrases (see csi-paper-review SKILL.md).
_UNCONFIRMED = re.compile(r"미확인|확인 못 함|확인하지 못했|원문 확인 필요")
CHECK_RESULTS, CHECK_CHANNEL, CHECK_AFFILIATION = "결과 수치", "채널 모델", "소속"


def needs_check(meta: dict, body: str) -> list[str]:
    """What a reader should still confirm in the original paper before quoting it.
    Results: an unconfirmed marker in headline_result or in the Simulation setup / Results /
    Limitations sections. Channel model: '?' or a marker in channel_model. Affiliation: a '?' entry."""
    out = []
    text = " ".join([str(meta.get("headline_result", ""))] + [
        line for h in ("Simulation setup", "Results (baseline 대비)", "Limitations") for line in section_lines(body, h)])
    if _UNCONFIRMED.search(text):
        out.append(CHECK_RESULTS)
    channel = str(meta.get("channel_model", ""))
    if channel.strip().startswith("?") or _UNCONFIRMED.search(channel):
        out.append(CHECK_CHANNEL)
    if any(a.strip() == "?" for a in as_list(meta.get("affiliation"))):
        out.append(CHECK_AFFILIATION)
    return out


def as_list(value) -> list[str]:
    if value is None:
        return []
    return [str(v) for v in value] if isinstance(value, list) else [str(value)]
