import requests
from bs4 import BeautifulSoup

def fetch_dom_text(url):
    """
    Fetch and extract text content from a URL's DOM.
    
    Args:
        url: The URL to fetch
    
    Returns:
        str: Extracted text from the page
    """
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"}
    r = requests.get(url, headers=headers, timeout=15)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    return soup.get_text(separator="\n")

def fetch_dom_with_playwright(url):
    """
    Fetch DOM content using Playwright (handles JS-rendered content).
    
    Args:
        url: The URL to fetch
    
    Returns:
        str: Extracted text from the page
    """
    from playwright.sync_api import sync_playwright
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = context.new_page()
        page.set_extra_http_headers({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1"
        })
        page.goto(url, wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(2000)  # Wait for dynamic content
        content = page.content()
        browser.close()
    
    soup = BeautifulSoup(content, "html.parser")
    return soup.get_text(separator="\n")

def extract_rating_from_dom(url):
    """
    Try to extract rating from DOM attributes/structure (for Flipkart/Amazon).
    
    Args:
        url: The URL to fetch
    
    Returns:
        float or None: Rating value if found, None otherwise
    """
    from playwright.sync_api import sync_playwright
    import re
    
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            page = context.new_page()
            page.set_extra_http_headers({
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate, br",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1"
            })
            page.goto(url, wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(2000)
            
            # Try various selectors to find rating
            rating = None
            
            # Try Flipkart-specific patterns
            if "flipkart" in url.lower():
                selectors = [
                    '[class*="XQDdHH"]',  # Common Flipkart rating class
                    '[class*="Rating"]',
                    '[class*="rating"]',
                    '[itemprop="ratingValue"]',
                    '[aria-label*="rating"]',
                    '[aria-label*="Rating"]',
                ]
                for selector in selectors:
                    try:
                        elements = page.query_selector_all(selector)
                        for elem in elements[:5]:  # Check first 5 matches
                            text = elem.inner_text() or elem.get_attribute("aria-label") or ""
                            # Look for decimal number 0-5
                            match = re.search(r'(\d+\.?\d*)', text)
                            if match:
                                val = float(match.group(1))
                                if 0 <= val <= 5:
                                    rating = val
                                    break
                        if rating:
                            break
                    except:
                        continue
            
            # Try generic patterns for other sites
            if not rating:
                # Look in text content for rating patterns
                page_text = page.inner_text("body")
                patterns = [
                    r'(\d+\.?\d*)\s*(?:out\s+of\s+5|stars?|★|⭐)',
                    r'(\d+\.?\d*)\s*\/\s*5',
                ]
                for pattern in patterns:
                    match = re.search(pattern, page_text, re.IGNORECASE)
                    if match:
                        val = float(match.group(1))
                        if 0 <= val <= 5:
                            rating = val
                            break
            
            browser.close()
            return rating
    except Exception as e:
        print(f"Error extracting rating from DOM: {e}")
        return None

if __name__=="__main__":
    url = "https://www.meesho.com/example-product-url"
    try:
        txt = fetch_dom_text(url)
        print(txt[:2000])
    except Exception as e:
        print(f"DOM fetch failed: {e}, trying with Playwright...")
        txt = fetch_dom_with_playwright(url)
        print(txt[:2000])

