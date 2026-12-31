from app.privacy import redact_pii


def _make_alnum_cnpj(prefix12: str) -> str:
    def _digit(part: str) -> int:
        weights = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
        if len(part) == 13:
            weights = [6, *weights]
        total = sum((ord(ch) - 48) * w for ch, w in zip(part, weights, strict=True))
        rem = total % 11
        return 0 if rem < 2 else 11 - rem

    d1 = _digit(prefix12)
    d2 = _digit(prefix12 + str(d1))
    return f"{prefix12}{d1}{d2}"


def test_redacts_formatted_and_unformatted_numeric_cnpj() -> None:
    raw = "Borrower CNPJ 12.345.678/0001-95 and guarantor 11222333000181."
    res = redact_pii(raw)

    assert "12.345.678/0001-95" not in res.text
    assert "11222333000181" not in res.text
    assert res.redactions["REDACTED_CNPJ"] == 2


def test_redacts_alphanumeric_cnpj_2026_standard() -> None:
    valid_raw = _make_alnum_cnpj("12ABC34501DE")
    formatted = "12.ABC.345/01DE-00"
    text = f"New branch {formatted} and raw {valid_raw}. Non-CNPJ word: DOCUMENTATIONS."

    res = redact_pii(text)

    assert formatted not in res.text
    assert valid_raw not in res.text
    assert "DOCUMENTATIONS" in res.text
    assert res.redactions["REDACTED_CNPJ"] == 2


def test_redacts_cpf_bank_account_and_email() -> None:
    text = (
        "Client CPF 123.456.789-00, Agencia 1234-5 Conta 98765-X, "
        "contact analyst@bank.com.br."
    )
    res = redact_pii(text)

    assert "123.456.789-00" not in res.text
    assert "98765-X" not in res.text
    assert "analyst@bank.com.br" not in res.text
    assert res.redactions == {
        "REDACTED_CPF": 1,
        "REDACTED_ACCOUNT": 1,
        "REDACTED_EMAIL": 1,
    }
