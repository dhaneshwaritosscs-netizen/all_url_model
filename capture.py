from playwright.sync_api import sync_playwright
from PIL import Image
import io

def capture_fullpage(url: str, out_path: str = "screenshot.png", viewport=(1280, 2000)):
    """
    Capture a full page screenshot of a URL using Playwright.
    
    Args:
        url: The URL to capture
        out_path: Output path for the screenshot
        viewport: Viewport size (width, height)
    
    Returns:
        str: Path to the saved screenshot
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        # Set realistic user agent and headers
        context = browser.new_context(
            viewport={"width": viewport[0], "height": viewport[1]},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = context.new_page()
        # Add extra headers
        page.set_extra_http_headers({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1"
        })
        # For Amazon, use longer timeout and different wait strategy
        if "amazon" in url.lower():
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(5000)  # Wait longer for Amazon's dynamic content
        else:
            page.goto(url, wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(2000)
        
        # Take viewport screenshot only (visible area, not full page)
        # This captures only what's visible on screen (top portion)
        page.screenshot(path=out_path, full_page=False)
        browser.close()
    return out_path

if __name__ == "__main__":
    url = "https://www.meesho.com/example-product-url"   # replace
    p = capture_fullpage(url, "product_page.png")
    print("Saved:", p)

