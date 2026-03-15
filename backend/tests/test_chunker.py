from app.services.text_chunker import TextChunker


def test_split_text_creates_overlap_chunks() -> None:
    chunker = TextChunker(chunk_size=10, chunk_overlap=2)
    text = "abcdefghijklmnopqrstuvwxyz"

    chunks = chunker.split_text(text)

    assert len(chunks) == 3
    assert chunks[0].text == "abcdefghij"
    assert chunks[1].text.startswith("ijklmnop")
    assert chunks[2].text.endswith("yz")
