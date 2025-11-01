from PIL import Image
import pytesseract
import easyocr
import platform

# Windows tesseract path configuration (if needed)
# Uncomment and set path if tesseract is not in PATH
# pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

def ocr_pytesseract(image_path: str) -> str:
    """
    Extract text from image using pytesseract.
    
    Args:
        image_path: Path to the image file
    
    Returns:
        str: Extracted text
    """
    img = Image.open(image_path)
    text = pytesseract.image_to_string(img)
    return text

# optional (usually better on product pages with mixed fonts)
_reader = None
def ocr_easyocr(image_path: str, lang_list=['en']) -> str:
    """
    Extract text from image using easyocr (usually better for mixed fonts).
    
    Args:
        image_path: Path to the image file
        lang_list: List of language codes to use
    
    Returns:
        str: Extracted text joined by newlines
    """
    global _reader
    if _reader is None:
        _reader = easyocr.Reader(lang_list, gpu=False)  # set gpu=True if available
    result = _reader.readtext(image_path, detail=0)
    return "\n".join(result)

if __name__ == "__main__":
    img = "product_page.png"
    t1 = ocr_pytesseract(img)
    t2 = ocr_easyocr(img)
    print("----- pytesseract -----\n", t1[:1000])
    print("----- easyocr -----\n", t2[:1000])

