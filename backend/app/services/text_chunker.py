from dataclasses import dataclass


@dataclass(slots=True)
class TextChunk:
    index: int
    text: str


class TextChunker:
    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 120) -> None:
        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap deve ser menor que chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def split_text(self, text: str) -> list[TextChunk]:
        normalized = text.strip()
        if not normalized:
            return []

        chunks: list[TextChunk] = []
        start = 0
        index = 0
        step = self.chunk_size - self.chunk_overlap

        while start < len(normalized):
            end = min(start + self.chunk_size, len(normalized))
            chunk_text = normalized[start:end].strip()

            if chunk_text:
                chunks.append(TextChunk(index=index, text=chunk_text))
                index += 1

            if end >= len(normalized):
                break

            start += step

        return chunks
