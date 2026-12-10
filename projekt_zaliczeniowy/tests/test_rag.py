from app.config import get_settings
from app.rag.chunker import chunk_document
from app.rag.context import pack_context
from app.services import make_retriever


def test_chunk_ids_and_headings():
    chunks = chunk_document("a.md", "# T\n\n## S1\ntekst jeden\n\n## S2\n" + "zdanie. " * 200, size=300, overlap=50)
    assert chunks[0].chunk_id == "a.md#0" and chunks[0].heading == "S1"
    assert len({c.chunk_id for c in chunks}) == len(chunks)
    assert all(len(c.text) <= 300 for c in chunks)


def test_retrieval_finds_expected_doc():
    r = make_retriever(get_settings())
    res = r.retrieve("maksymalna temperatura wygrzewania", k=3, mode="topk")
    assert res[0].chunk.source == "procedury/wygrzewanie.md"


def test_mmr_and_rerank_return_k_unique():
    r = make_retriever(get_settings())
    for kw in ({"mode": "mmr"}, {"mode": "topk", "rerank": True}):
        res = r.retrieve("czujnik ciśnienia", k=4, **kw)
        assert len(res) == 4 and len({x.chunk.chunk_id for x in res}) == 4


def test_context_has_metadata_and_limit():
    r = make_retriever(get_settings())
    ctx = pack_context(r.retrieve("pompa turbomolekularna", k=5), max_chars=700)
    assert "chunk_id=" in ctx.text and "source=" in ctx.text
    assert len(ctx.text) <= 760
