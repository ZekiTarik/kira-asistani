"""
Masks personal data with a predictable format (IBAN, e-mail, Turkish ID number, phone) in contract text.
Note: free-form data such as names and addresses cannot be caught this way.
Try it:  python -m app.masking
"""
import re

# Order matters: long, unambiguous patterns first (IBAN, e-mail), then the ID number, phone last.
# (?<!\d) means "not preceded by a digit", (?!\d) means "not followed by a digit".
# Together they stop a pattern from cutting a piece out of a longer number.
PATTERNS = [
    # TR + 24 digits, optionally separated by spaces: TR12 0006 1005 1978 6457 8413 26
    ("[IBAN]", re.compile(r"\bTR\s?\d{2}(?:\s?\d{4}){5}\s?\d{2}\b", re.IGNORECASE)),
    ("[E-POSTA]", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    # 11 digits not starting with 0 (format of the Turkish national ID number, TCKN)
    ("[TCKN]", re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)")),
    # Formats like +90 532 123 45 67, 0532 123 4567, (0212) 123 45 67
    ("[TELEFON]", re.compile(r"(?<!\d)(?:\+90[\s-]?)?\(?0?\d{3}\)?[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)")),
]


def mask_personal_data(text):
    for placeholder, pattern in PATTERNS:
        text = pattern.sub(placeholder, text)
    return text


if __name__ == "__main__":
    sample = (
        "Kiraya veren Ahmet Yılmaz (TC: 12345678901), kira bedelini TR12 0006 1005 1978 6457 8413 26 "
        "numaralı hesaba yatıracaktır. İletişim: 0532 123 45 67, (0212) 555 44 33, ahmet.yilmaz@ornek.com. "
        "Kira bedeli 25.000 TL olup her ayın 5. günü ödenir. 20/2/1930 tarihli 1567 sayılı Kanun saklıdır."
    )
    print("BEFORE:", sample)
    print("AFTER :", mask_personal_data(sample))
