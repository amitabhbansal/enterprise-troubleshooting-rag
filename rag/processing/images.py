"""Associate image occurrences with attachment metadata in the same snapshot."""
import re
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup
from pydantic import BaseModel, ConfigDict, Field

from rag.models import ContentSection


class AttachmentMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")

    sys_id: str | None = None
    file_name: str | None = None
    size_bytes: int | None = Field(default=None, ge=0)
    state: str | None = None


class ImageReference(BaseModel):
    src: str | None
    alt_text: str | None
    attachment_id: str | None
    matched: bool
    file_name: str | None
    size_bytes: int | None
    section: str | None = None


class ImageExtraction(BaseModel):
    images: list[ImageReference] = Field(default_factory=list)
    attachments: list[AttachmentMetadata] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def extract_attachment_id(src: str) -> str | None:
    """Only the two verified relative source formats identify local attachments."""
    try:
        url = urlsplit(src.strip())
    except ValueError:
        return None
    if url.scheme or url.netloc:
        return None

    if url.path.endswith(".iix"):
        candidate = url.path.removesuffix(".iix")
    elif url.path == "/sys_attachment.do":
        params = parse_qs(url.query, keep_blank_values=True)
        ids = params.get("sys_id", [])
        if len(ids) != 1:
            return None
        candidate = ids[0]
    else:
        return None

    if re.fullmatch(r"[0-9a-fA-F]{32}", candidate):
        return candidate
    return None


def extract_images(
    content: str | list[ContentSection], attachments: object = None
) -> ImageExtraction:
    result = ImageExtraction()
    by_id: dict[str, AttachmentMetadata | None] = {}
    if attachments is None:
        attachments = []
    if not isinstance(attachments, list):
        result.warnings.append("Expected an attachment list.")
        attachments = []

    for index, entry in enumerate(attachments, start=1):
        if not isinstance(entry, dict):
            result.warnings.append(f"Attachment {index}: invalid metadata.")
            continue
        data = entry.copy()
        size = data.get("size_bytes")
        if size is not None and not re.fullmatch(r"[0-9]{1,20}", str(size)):
            data["size_bytes"] = None
            result.warnings.append(f"Attachment {index}: invalid size_bytes.")
        for field in ("sys_id", "file_name", "state"):
            if data.get(field) is not None and not isinstance(data[field], str):
                data[field] = None
                result.warnings.append(f"Attachment {index}: invalid {field}.")
        metadata = AttachmentMetadata.model_validate(data)
        result.attachments.append(metadata)
        key = metadata.sys_id
        if not key:
            result.warnings.append(f"Attachment {index}: missing sys_id.")
        elif key in by_id:
            by_id[key] = None
            result.warnings.append(f"Attachment {index}: duplicate sys_id.")
        else:
            by_id[key] = metadata

    blocks = []
    if isinstance(content, str):
        blocks.append((None, content))
    else:
        for section in content:
            blocks.append((section.label, section.content))

    for label, html in blocks:
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup.find_all("img"):
            src = tag.get("src", "").strip() or None
            alt = tag.get("alt", "").strip() or None
            attachment_id = extract_attachment_id(src) if src else None
            metadata = by_id.get(attachment_id) if attachment_id else None
            image = ImageReference(
                src=src,
                alt_text=alt,
                attachment_id=attachment_id,
                matched=metadata is not None,
                file_name=metadata.file_name if metadata else None,
                size_bytes=metadata.size_bytes if metadata else None,
                section=label,
            )
            result.images.append(image)
            number = len(result.images)
            if not src:
                result.warnings.append(f"Image {number}: missing src.")
            elif not attachment_id:
                result.warnings.append(f"Image {number}: unrecognized attachment source.")
            elif metadata is None:
                result.warnings.append(f"Image {number}: no unique attachment for {attachment_id}.")
    return result
