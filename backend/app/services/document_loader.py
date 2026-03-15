from io import BytesIO
from pathlib import Path

import httpx
from bs4 import BeautifulSoup
from docx import Document as DocxDocument
from fastapi import UploadFile
from pypdf import PdfReader

from app.utils.text import clean_text, infer_title_from_url

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".md", ".txt"}
SUPPORTED_SOURCE_TYPES = {"pdf", "docx", "md", "txt", "url"}


class UnsupportedSourceError(ValueError):
    pass


async def extract_text_from_upload(file: UploadFile) -> tuple[str, str, str, bytes]:
    extension = Path(file.filename or "").suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise UnsupportedSourceError("Tipo de arquivo não suportado. Use PDF, DOCX, MD ou TXT.")

    file_bytes = await file.read()
    if not file_bytes:
        raise ValueError("Arquivo vazio.")

    if extension == ".pdf":
        try:
            reader = PdfReader(BytesIO(file_bytes), strict=False)
        except Exception as exc:
            raise ValueError("PDF inválido ou corrompido.") from exc

        page_texts: list[str] = []
        extraction_failures = 0
        for page in reader.pages:
            try:
                page_texts.append(page.extract_text() or "")
            except Exception:
                extraction_failures += 1

        text = "\n".join(page_texts)
        if not clean_text(text):
            if extraction_failures > 0:
                raise ValueError("Não foi possível extrair texto deste PDF. O arquivo pode estar corrompido.")
            raise ValueError("Não foi possível extrair texto deste PDF. Ele pode conter apenas imagem.")
    elif extension == ".docx":
        try:
            document = DocxDocument(BytesIO(file_bytes))
        except Exception as exc:
            raise ValueError("DOCX inválido ou corrompido.") from exc
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    else:
        text = file_bytes.decode("utf-8", errors="ignore")

    if not clean_text(text):
        raise ValueError("Não foi possível extrair conteúdo textual do arquivo enviado.")

    source_type = extension.replace(".", "")
    title = file.filename or f"documento{extension}"
    return clean_text(text), source_type, title, file_bytes


async def extract_text_from_url(url: str) -> tuple[str, str]:
    async with httpx.AsyncClient(follow_redirects=True, timeout=20.0) as client:
        response = await client.get(url)
        response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    main_content = soup.find("main") or soup.find("article") or soup.body or soup
    text = clean_text(main_content.get_text(separator=" ", strip=True))
    title = clean_text(soup.title.get_text()) if soup.title and soup.title.get_text(strip=True) else infer_title_from_url(url)
    if not text:
        raise ValueError("Não foi possível extrair texto útil da URL informada.")
    return text, title
