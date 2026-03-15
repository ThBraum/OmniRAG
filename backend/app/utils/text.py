import re


def normalize_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def clean_text(value: str) -> str:
    cleaned = value.replace("\x00", " ")
    cleaned = cleaned.replace("\ufeff", " ")
    return normalize_whitespace(cleaned)


def infer_title_from_url(url: str) -> str:
    normalized = url.rstrip("/")
    slug = normalized.split("/")[-1] or normalized.split("//")[-1]
    return slug.replace("-", " ").replace("_", " ").strip().title() or "Página web"
