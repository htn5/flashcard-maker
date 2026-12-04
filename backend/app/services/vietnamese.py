import re

# Letters that only occur in Vietnamese (among the languages we expect).
_VIETNAMESE_LETTERS = (
    "ăâđêôơư"
    "áàảãạấầẩẫậắằẳẵặ"
    "éèẻẽẹếềểễệ"
    "íìỉĩị"
    "óòỏõọốồổỗộớờởỡợ"
    "úùủũụứừửữự"
    "ýỳỷỹỵ"
)

_VIETNAMESE_RE = re.compile(f"[{_VIETNAMESE_LETTERS}]", re.IGNORECASE)


def has_vietnamese_letters(text: str) -> bool:
    """Return True if the text contains any Vietnamese-specific letter."""
    return _VIETNAMESE_RE.search(text) is not None


def count_vietnamese_letters(text: str) -> int:
    return len(_VIETNAMESE_RE.findall(text))
