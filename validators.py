"""Phone number normalisation for Kazakhstan / CIS clients.

One function decides what a phone number is, so the website form, `POST /api/leads`, the CRM and the wa.me links
can never disagree:

    7083252520   (10 digits, no country code)  -> +7 708 325 25 20
    87083252520  (11 digits, trunk prefix 8)   -> +7 708 325 25 20
    +77083252520 / 7 (708) 325-25-20           -> +7 708 325 25 20
    +998 90 123 45 67 (other CIS / E.164)      -> +998 90 123 45 67
"""

from __future__ import annotations

import re
from dataclasses import dataclass

PHONE_ERROR = "Введите корректный номер телефона с кодом страны, например +7 708 325 25 20"

_ALLOWED_CHARS = re.compile(r"^[0-9\s+\-().]+$")
# Country codes of the neighbouring CIS markets that are accepted as 11-digit numbers (everything of 12–15 digits
# is accepted as an international E.164 number).
_CIS_CODES = ("373", "374", "375", "380", "992", "993", "994", "995", "996", "998")
_MIN_DIGITS, _MAX_DIGITS = 10, 15


class PhoneError(ValueError):
    """The text cannot be turned into a phone number."""

    def __init__(self) -> None:
        super().__init__(PHONE_ERROR)


@dataclass(frozen=True)
class Phone:
    digits: str          # international digits, no '+': "77083252520"
    display: str         # "+7 708 325 25 20"

    @property
    def wa_digits(self) -> str:
        return self.digits

    @property
    def wa_url(self) -> str:
        return f"https://wa.me/{self.digits}"


def _format(digits: str) -> str:
    if digits.startswith("7") and len(digits) == 11:
        return f"+7 {digits[1:4]} {digits[4:7]} {digits[7:9]} {digits[9:11]}"
    code = next((c for c in _CIS_CODES if digits.startswith(c)), digits[:3])
    rest = digits[len(code):]
    groups, sizes = [], (2, 3, 2)
    for size in sizes:
        if rest:
            groups.append(rest[:size])
            rest = rest[size:]
    if rest:
        groups.append(rest)
    return " ".join([f"+{code}", *groups])


def parse_phone(raw: object) -> Phone:
    """Return the normalised number or raise PhoneError (the message is shown to the client as is)."""
    text = str(raw or "").strip()
    if not text or not _ALLOWED_CHARS.match(text):
        raise PhoneError()
    digits = re.sub(r"\D", "", text)
    if not (_MIN_DIGITS <= len(digits) <= _MAX_DIGITS):
        raise PhoneError()
    if len(digits) > 11 and digits[0] in "78":      # +7 is only ever followed by 10 digits; there is no country code 8
        raise PhoneError()
    if len(digits) == 10 and text.lstrip().startswith("+7"):
        raise PhoneError()                         # "+7 708 325 25 2": an explicit country code with a digit missing
    if len(digits) == 10:
        if digits[0] not in "3456789":           # a national KZ/RU number never starts with 0, 1 or 2
            raise PhoneError()
        digits = "7" + digits
    elif len(digits) == 11:
        if digits[0] == "8":
            digits = "7" + digits[1:]
        elif digits[0] == "7":
            if digits[1] not in "3456789":
                raise PhoneError()
        elif not digits.startswith(_CIS_CODES):
            raise PhoneError()
    return Phone(digits=digits, display=_format(digits))


def normalize_phone(raw: object) -> str:
    """`+7 708 325 25 20`; raises PhoneError for anything that is not a plausible number."""
    return parse_phone(raw).display


def phone_digits(raw: object) -> str:
    return parse_phone(raw).digits


def whatsapp_digits(raw: object) -> str:
    """Digits for https://wa.me/<digits>. Never raises: stored legacy values are repaired where possible."""
    try:
        return parse_phone(raw).digits
    except PhoneError:
        return re.sub(r"\D", "", str(raw or ""))


def whatsapp_link(raw: object, text: str | None = None) -> str:
    from urllib.parse import quote

    base = f"https://wa.me/{whatsapp_digits(raw)}"
    return f"{base}?text={quote(text, safe='')}" if text else base
