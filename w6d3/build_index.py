# build_index.py
import sys
from pathlib import Path

from chunking import structure_chunking
from embeddings_local import embed_batch, EMBED_MODEL
from index_builder import save_index

BASE = Path(__file__).parent.resolve()
DOCS = BASE / "documents"
OUT = BASE / "out"
OUT.mkdir(exist_ok=True)


def main():
    if not DOCS.exists():
        print(f"❌ {DOCS} не найден")
        return 1

    docs = []
    for p in sorted(DOCS.glob("*.md")):
        docs.append({"source": p.name, "text": p.read_text(encoding="utf-8")})
    if not docs:
        print("❌ documents/ пуст")
        return 1

    print(f"📚 Документов: {len(docs)}")
    all_chunks = []
    for d in docs:
        chunks = structure_chunking(d["text"], d["source"])
        all_chunks.extend(chunks)
        print(f"   {d['source']:<25} → {len(chunks)} чанков")

    print(f"\n🔢 Эмбеддинги через {EMBED_MODEL}: {len(all_chunks)} чанков...")
    vectors = embed_batch([c.text for c in all_chunks])
    print(f"   Получено векторов: {len(vectors)}, dim={len(vectors[0])}")

    path = OUT / "index_structure_local.json"
    save_index(all_chunks, vectors, path, metadata={
        "strategy": "structure",
        "embed_model": EMBED_MODEL,
        "documents": [d["source"] for d in docs],
        "chunk_size_target": 1200,
    })
    print(f"\n✅ Индекс: {path} ({path.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)