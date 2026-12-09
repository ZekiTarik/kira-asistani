"""
Masks personal data in contract text before it is sent to any external service, and puts it back
in the answers shown to the user (reversible masking):

  "Kiraya veren: Ayşe Demir, TC 12345678901"  ->  "Kiraya veren: [KİŞİ_1], TC [TCKN_1]"

Masked: ID numbers, IBANs, phone numbers and e-mail addresses anywhere in the text; names and
addresses written in labelled fields ("Kiraya veren: ...", "Kiracının Adı Soyadı: ...", "Adres: ...",
"Kiralanan: ..."), and every later occurrence of those names. Names written only inside a clause,
without a label, cannot be recognized this way.
Try it:  python -m app.masking
"""
import re

# Order matters: long, unambiguous patterns first (IBAN, e-mail), then the ID number, phone last.
# (?<!\d) means "not preceded by a digit", (?!\d) means "not followed by a digit".
# Together they stop a pattern from cutting a piece out of a longer number.
PATTERNS = [
    # TR + 24 digits, optionally separated by spaces: TR12 0006 1005 1978 6457 8413 26
    ("IBAN", re.compile(r"\bTR\s?\d{2}(?:\s?\d{4}){5}\s?\d{2}\b", re.IGNORECASE)),
    ("E-POSTA", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    # 11 digits not starting with 0 (format of the Turkish national ID number, TCKN)
    ("TCKN", re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)")),
    # Formats like +90 532 123 45 67, 0532 123 4567, (0212) 123 45 67
    ("TELEFON", re.compile(r"(?<!\d)(?:\+90[\s-]?)?\(?0?\d{3}\)?[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)")),
]

# Labels are matched case-insensitively ((?i:...)), but only at the start of a line, so clause text
# such as "2- Kiracı aşağıdaki giderleri öder: ..." is never taken for a label.
PARTY = r"(?i:kiraya\s+veren(?:in)?|kiralayan(?:ın)?|kiracı(?:nın)?|(?:müteselsil\s+)?kefil(?:in)?|garantör(?:ün)?)"
NAME_LABEL = r"(?i:ad[ıi]\s*[-/]?\s*soyad[ıi])"
ADDRESS_LABEL = r"(?i:adres(?:i)?|ik[aâ]metg[aâ]h(?:ı)?|kiralanan(?:ın)?(?:\s+adres(?:i)?)?)"
NOTE = r"(?:\s*\([^)\n]{0,30}\))?"  # optional "(Ev sahibi)" before the colon

# A name: two to four words, each capitalized ("Ayşe Demir") or in capitals ("KAYA").
NAME_WORD = r"(?:[A-ZÇĞİÖŞÜ][a-zçğıöşü]+|[A-ZÇĞİÖŞÜ]{2,})"
NAME_FIELD = re.compile(
    rf"^[ \t]*(?:{PARTY}(?:\s+{NAME_LABEL})?|{NAME_LABEL}){NOTE}\s*:[ \t]*"
    rf"(?P<value>{NAME_WORD}(?:[ \t]+{NAME_WORD}){{1,3}})",
    re.MULTILINE,
)
ADDRESS_FIELD = re.compile(
    rf"^[ \t]*(?:{PARTY}\s+)?{ADDRESS_LABEL}{NOTE}\s*:[ \t]*(?P<value>[^\n]*\S)",
    re.MULTILINE,
)


class Masker:
    """
    Masks one text and remembers what each placeholder stands for, so the answers can be unmasked.
    Use one Masker per contract: the same value always gets the same placeholder ([KİŞİ_1]).
    """

    def __init__(self):
        self.originals = {}   # placeholder -> original text, in the order they were created
        self._placeholders = {}  # (kind, original) -> placeholder

    def _placeholder(self, kind, original):
        key = (kind, original)
        if key not in self._placeholders:
            count = sum(1 for k, _ in self._placeholders if k == kind) + 1
            placeholder = f"[{kind}_{count}]"
            self._placeholders[key] = placeholder
            self.originals[placeholder] = original
        return self._placeholders[key]

    def mask(self, text):
        for kind, pattern in PATTERNS:
            text = pattern.sub(lambda m, kind=kind: self._placeholder(kind, m.group()), text)

        # Names found in labelled fields are masked wherever they appear later in the contract.
        for name in dict.fromkeys(m.group("value") for m in NAME_FIELD.finditer(text)):
            placeholder = self._placeholder("KİŞİ", name)
            text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", placeholder, text)

        def mask_address(match):
            value = match.group("value")
            return match.group()[: match.start("value") - match.start()] + self._placeholder("ADRES", value)

        return ADDRESS_FIELD.sub(mask_address, text)

    def unmask(self, text):
        """Puts the original values back. Newest first: an address may contain an older [TELEFON_1]."""
        if not text:
            return text
        for placeholder, original in reversed(self.originals.items()):
            text = text.replace(placeholder, original)
        return text


def mask_personal_data(text):
    """Masks a text when the originals are not needed afterwards."""
    return Masker().mask(text)


if __name__ == "__main__":
    sample = (
        "Kiraya veren: Ahmet Yılmaz, TC: 12345678901\n"
        "Adres: Moda Mah. Örnek Sok. No: 5 Kadıköy/İstanbul, Tel: 0532 123 45 67\n"
        "1- Kira bedeli TR12 0006 1005 1978 6457 8413 26 numaralı hesaba yatırılır; "
        "Ahmet Yılmaz'a ahmet.yilmaz@ornek.com adresinden ulaşılır.\n"
        "2- Kira bedeli 25.000 TL olup her ayın 5. günü ödenir."
    )
    masker = Masker()
    masked = masker.mask(sample)
    print("BEFORE:\n" + sample + "\n\nAFTER:\n" + masked + "\n\nRESTORED EQUALS ORIGINAL:", masker.unmask(masked) == sample)