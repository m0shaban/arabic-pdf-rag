import re
try:
    import arabic_reshaper
    from bidi.algorithm import get_display
    HAS_RESHAPER = True
except ImportError:
    HAS_RESHAPER = False

def normalize_arabic_text(text: str) -> str:
    """
    Clean and normalize raw Arabic text strings.
    - Standardizes Alef variations (أ, إ, آ -> ا)
    - Removes Tatweel / Kashida (ـ)
    - Removes Diacritics (Harakat)
    - Cleans extra spaces
    """
    if not text:
        return ""
    
    # Remove Tatweel
    text = re.sub(r'ـ+', '', text)
    
    # Remove Arabic Diacritics (Harakat)
    harakat_pattern = re.compile(r'[\u064B-\u0652]')
    text = re.sub(harakat_pattern, '', text)
    
    # Normalize Alef forms
    text = re.sub(r'[أإآ]', 'ا', text)
    
    # Normalize Teh Marbuta (ة -> ه) optionally or keep clean
    text = re.sub(r'\s+', ' ', text).strip()
    
    return text

def fix_bidi_text(text: str) -> str:
    """
    Fix Right-to-Left (RTL) text orientation for mangled Arabic text.
    """
    if not text:
        return ""
    if HAS_RESHAPER:
        try:
            reshaped_text = arabic_reshaper.reshape(text)
            return get_display(reshaped_text)
        except Exception:
            return text
    return text
