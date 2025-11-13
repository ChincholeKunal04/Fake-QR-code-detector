import numpy as np
from PIL import Image
import cv2
import requests
import tldextract
import re
import math

# ---------------------------
# QR Decode (Robust)
# ---------------------------
def decode_qr(image):
    # Resize to standard size for reliable detection
    image = image.resize((800, 800))

    # Convert to OpenCV format
    cv_img = cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2BGR)
    detector = cv2.QRCodeDetector()

    # First attempt
    data, _, _ = detector.detectAndDecode(cv_img)
    if data:
        print("Decoded QR Data:", data)
        return data

    # Fallback: convert to grayscale + threshold
    gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
    _, th = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    data, _, _ = detector.detectAndDecode(th)

    print("Decoded QR Data:", data)
    return data if data else None


# ---------------------------
# URL Analysis Tools
# ---------------------------

SUSPICIOUS_TLDS = {
    "xyz","top","click","link","fit","fun","monster","live","pw","ml","ga","gq","tk","work",
    "shop","online","info","buzz","club","win","party"
}

PHISHING_KEYWORDS = {
    "login","verify","secure","account","update","confirm","reset","unlock",
    "support","refund","payment","bank","gift","offer","bonus","prize","otp"
}

LEGIT_BRANDS = {
    "google","amazon","facebook","instagram","twitter","microsoft","apple","paypal",
    "phonepe","paytm","gpay","youtube","flipkart"
}


def domain_score(domain):
    score = 0

    ext = tldextract.extract(domain)
    root = ext.domain
    tld = ext.suffix

    # 1) Suspicious TLD
    if tld in SUSPICIOUS_TLDS:
        print("⚠ Suspicious TLD:", tld)
        score -= 0.3

    # 2) Very long domain or multiple hyphens
    if len(domain) > 30 or domain.count('-') >= 2:
        print("⚠ Suspicious: long or hyphenated domain:", domain)
        score -= 0.2

    # 3) Contains phishing keywords
    if any(k in domain.lower() for k in PHISHING_KEYWORDS):
        print("⚠ Phishing keyword in domain:", domain)
        score -= 0.3

    # 4) Looks like a brand impersonation
    for brand in LEGIT_BRANDS:
        if brand in root.lower() and root.lower() != brand:
            print("⚠ Looks like fake brand:", root)
            score -= 0.4

    return score


def check_redirects(url):
    try:
        r = requests.get(url, timeout=5, allow_redirects=True)
        if len(r.history) >= 2:
            print("⚠ Multiple redirects:", len(r.history))
            return -0.2
        return 0
    except:
        print("⚠ URL unreachable")
        return -0.5


def check_https(url):
    if url.startswith("https://"):
        return 0.1
    else:
        print("⚠ Does not use HTTPS")
        return -0.3


# ---------------------------
# FINAL QR → URL → VERDICT MODEL
# ---------------------------
def predict_qr(image):
    print("\n-----------------------------")
    print("       QR SCAN START")
    print("-----------------------------\n")

    # Step 1: Decode QR
    url = decode_qr(image)
    if not url:
        return {"prediction": "fake", "confidence": 90}

    print("Extracted URL:", url)

    # Step 2: Extract domain
    ext = tldextract.extract(url)
    domain_full = ext.domain + "." + ext.suffix
    print("Domain:", domain_full)

    score = 0.5  # base

    # Step 3: Domain analysis
    score += domain_score(domain_full)

    # Step 4: Redirect analysis
    score += check_redirects(url)

    # Step 5: HTTPS check
    score += check_https(url)

    # Clamp score 0–1
    score = max(0.0, min(1.0, score))
    print("Final Score:", score)

    # Step 6: Final Decision
    if score >= 0.5:
        print("Result → REAL")
        return {"prediction": "real", "confidence": int(score * 100)}
    else:
        print("Result → FAKE")
        return {"prediction": "fake", "confidence": int((1 - score) * 100)}
