import re
from dataclasses import dataclass

_CPF_FORMATTED_RE = re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b")
_CPF_DIGITS_RE = re.compile(r"\b\d{11}\b")

_CNPJ_FORMATTED_RE = re.compile(
    r"\b[A-Za-z0-9]{2}\.[A-Za-z0-9]{3}\.[A-Za-z0-9]{3}/[A-Za-z0-9]{4}-\d{2}\b"
)
_CNPJ_RAW_RE = re.compile(r"\b(?=[A-Za-z0-9]*\d)[A-Za-z0-9]{12}\d{2}\b")

_BANK_ACCOUNT_RE = re.compile(
    r"(?i)\b(?:ag[êe]ncia|ag\.?)\s*\d{4}(?:-\d)?(?:\s*[/,;e]?\s*(?:conta|c/c|cc)\s*\d{4,12}-[0-9Xx])?"
    r"|\b(?:conta(?:\s+corrente|\s+poupan[çc]a)?|c/c)\s*:?\s*\d{4,12}-[0-9Xx]\b"
)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


@dataclass(frozen=True)
class RedactionResult:
    text: str
    redactions: dict[str, int]


def _is_valid_cpf(digits: str) -> bool:
    if len(digits) != 11 or len(set(digits)) == 1:
        return False
    nums = [int(c) for c in digits]
    for target in (9, 10):
        total = sum(nums[i] * ((target + 1) - i) for i in range(target))
        check = (total * 10) % 11
        if (0 if check == 10 else check) != nums[target]:
            return False
    return True


def _is_valid_cnpj_alnum(value: str) -> bool:
    """Validate numeric or 2026+ alphanumeric CNPJ using Receita Federal Mod-11 (ASCII - 48)."""
    code = value.upper()
    if len(code) != 14 or not code[-2:].isdigit() or len(set(code)) == 1:
        return False

    def _calc_digit(prefix: str) -> int:
        weights = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
        if len(prefix) == 13:
            weights = [6, *weights]
        total = sum((ord(ch) - 48) * w for ch, w in zip(prefix, weights, strict=True))
        rem = total % 11
        return 0 if rem < 2 else 11 - rem

    d1 = _calc_digit(code[:12])
    d2 = _calc_digit(code[:12] + str(d1))
    return code[-2:] == f"{d1}{d2}"


def redact_pii(text: str) -> RedactionResult:
    """Mask CPF, numeric/alphanumeric CNPJ, bank accounts, and emails."""
    counts: dict[str, int] = {}

    def _replace(
        pattern: re.Pattern[str],
        label: str,
        source: str,
        validator: object = None,
    ) -> str:
        def _sub(match: re.Match[str]) -> str:
            token = match.group(0)
            if callable(validator) and not validator(token):
                return token
            counts[label] = counts.get(label, 0) + 1
            return f"[{label}]"

        return pattern.sub(_sub, source)

    cleaned = _replace(_CNPJ_FORMATTED_RE, "REDACTED_CNPJ", text)
    cleaned = _replace(_CNPJ_RAW_RE, "REDACTED_CNPJ", cleaned, _is_valid_cnpj_alnum)
    cleaned = _replace(_CPF_FORMATTED_RE, "REDACTED_CPF", cleaned)
    cleaned = _replace(_CPF_DIGITS_RE, "REDACTED_CPF", cleaned, _is_valid_cpf)
    cleaned = _replace(_BANK_ACCOUNT_RE, "REDACTED_ACCOUNT", cleaned)
    cleaned = _replace(_EMAIL_RE, "REDACTED_EMAIL", cleaned)

    return RedactionResult(text=cleaned, redactions=counts)
