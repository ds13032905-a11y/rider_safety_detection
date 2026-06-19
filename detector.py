import cv2
import easyocr
import re

reader = easyocr.Reader(['en'])


def clean_text(text):
    text = text.upper()
    text = re.sub(r'[^A-Z0-9]', '', text)
    return text


# 🔥 ULTIMATE FIX
def fix_plate(text):
    text = text.upper()

    # remove wrong prefixes like IN, 1N, etc
    text = re.sub(r'^[^A-Z0-9]+', '', text)

    # 🔥 find last valid pattern
    match = re.search(r'[0-9]{2}[A-Z]{1,2}[0-9]{4}', text)

    if match:
        core = match.group()
        return "TN" + core

    # 🔥 fallback: last 7 chars
    if len(text) >= 7:
        return "TN" + text[-7:]

    return "NOT DETECTED"


def read_plate_text(image):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # 🔥 improve OCR
    gray = cv2.bilateralFilter(gray, 11, 17, 17)
    gray = cv2.convertScaleAbs(gray, alpha=1.5, beta=30)

    results = reader.readtext(gray)

    candidates = []

    for (_, text, prob) in results:
        cleaned = clean_text(text)

        if len(cleaned) >= 6:
            candidates.append(cleaned)

    # 🔥 direct match (best case)
    pattern = r'TN[0-9]{2}[A-Z]{1,2}[0-9]{4}'

    for c in candidates:
        match = re.search(pattern, c)
        if match:
            return match.group()

    # 🔥 fallback fix (FORCE TN)
    if candidates:
        best = max(candidates, key=len)
        return fix_plate(best)

    return "NOT DETECTED"