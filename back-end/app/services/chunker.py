from app.config import get_settings


def chunk_text(text: str, max_chars: int, overlap: int) -> list[str]:
    if not text:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        chunk = text[start:end]
        chunks.append(chunk)
        if end == len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def create_code_chunks(
    analysis_id: str,
    repo_url: str,
    repo_name: str,
    extracted_files: dict[str, str],
) -> list[dict]:
    settings = get_settings()
    all_chunks: list[dict] = []
    for path, content in extracted_files.items():
        file_chunks = chunk_text(content, settings.max_chunk_chars, settings.chunk_overlap_chars)
        for index, chunk in enumerate(file_chunks):
            chunk_id = f"{analysis_id}:{path}:{index}"
            all_chunks.append(
                {
                    "id": chunk_id,
                    "content": chunk,
                    "metadata": {
                        "analysis_id": analysis_id,
                        "repo_url": repo_url,
                        "repo_name": repo_name,
                        "path": path,
                        "chunk_index": index,
                    },
                }
            )
    return all_chunks
