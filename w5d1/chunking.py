# chunking.py
import re
from dataclasses import dataclass, asdict

FENCE = "`" * 3  # три backtick — не литерал, чтобы не ломать markdown в чате


@dataclass
class Chunk:
    chunk_id: str
    source: str
    strategy: str
    text: str
    start_char: int = 0
    end_char: int = 0
    section: str = ""
    heading_path: list = None

    def __post_init__(self):
        if self.heading_path is None:
            self.heading_path = []

    def to_dict(self):
        return asdict(self)


# ─── Стратегия 1: фиксированный размер ────────────────────────────────────
def fixed_chunking(text, source, chunk_size=1200, overlap=200):
    if not text.strip():
        return []
    if len(text) <= chunk_size:
        return [Chunk(
            chunk_id=f"{source}::fixed::0",
            source=source, strategy="fixed", text=text,
            start_char=0, end_char=len(text),
        )]
    chunks = []
    start = 0
    idx = 0
    step = chunk_size - overlap
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(Chunk(
            chunk_id=f"{source}::fixed::{idx}",
            source=source, strategy="fixed", text=text[start:end],
            start_char=start, end_char=end,
        ))
        idx += 1
        if end >= len(text):
            break
        start += step
    return chunks


# ─── Стратегия 2: по структуре ────────────────────────────────────────────
def structure_chunking(text, source, max_chars=1200):
    if not text.strip():
        return []
    sections = _split_by_headings(text)
    chunks = []
    idx = 0
    for sec in sections:
        body = sec["body"]
        if not body.strip():
            continue
        blocks = _split_into_blocks(body)
        current = []
        current_len = 0
        for block in blocks:
            block_len = len(block)
            if current and current_len + block_len + 2 > max_chars:
                chunks.append(Chunk(
                    chunk_id=f"{source}::structure::{idx}",
                    source=source, strategy="structure",
                    text="\n\n".join(current),
                    section=sec["heading"],
                    heading_path=list(sec["path"]),
                ))
                idx += 1
                current = [block]
                current_len = block_len
            else:
                current.append(block)
                current_len += block_len + 2
        if current:
            chunks.append(Chunk(
                chunk_id=f"{source}::structure::{idx}",
                source=source, strategy="structure",
                text="\n\n".join(current),
                section=sec["heading"],
                heading_path=list(sec["path"]),
            ))
            idx += 1
    return chunks


def _split_by_headings(text):
    lines = text.split("\n")
    sections = []
    stack = []
    current = {"heading": "", "level": 0, "body_lines": [], "path": []}

    def flush():
        if current["body_lines"] or current["heading"]:
            sections.append({
                "heading": current["heading"],
                "level": current["level"],
                "path": list(current["path"]),
                "body": "\n".join(current["body_lines"]),
            })

    for line in lines:
        m = re.match(r"^(#{1,3})\s+(.+?)\s*$", line)
        if m:
            flush()
            level = len(m.group(1))
            title = m.group(2)
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, title))
            current = {
                "heading": title, "level": level,
                "body_lines": [], "path": [t for (_, t) in stack[:-1]],
            }
        else:
            current["body_lines"].append(line)
    flush()
    return sections


def _split_into_blocks(text):
    blocks = []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        # fenced code block
        if line.strip().startswith(FENCE):
            block = [line]
            i += 1
            while i < len(lines):
                block.append(lines[i])
                if lines[i].strip().startswith(FENCE) and len(block) > 1:
                    i += 1
                    break
                i += 1
            blocks.append("\n".join(block))
            continue
        # table
        if line.strip().startswith("|"):
            block = [line]
            i += 1
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i])
                i += 1
            blocks.append("\n".join(block))
            continue
        # blank
        if not line.strip():
            i += 1
            continue
        # paragraph / list
        block = [line]
        i += 1
        while i < len(lines):
            nxt = lines[i]
            if not nxt.strip():
                break
            if nxt.strip().startswith(FENCE) or nxt.strip().startswith("|"):
                break
            block.append(nxt)
            i += 1
        blocks.append("\n".join(block))
    return blocks