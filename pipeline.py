import os
import json
import re
from capture import capture_fullpage
from ocr import ocr_easyocr, ocr_pytesseract
from scrape_dom import fetch_dom_text, fetch_dom_with_playwright
from call_model_hf import call_hf_inference, extract_json_from_response

# Prompt template for review extraction
REVIEW_PROMPT_TEMPLATE = """Extract rating, ratings count, reviews count, and customer review from the FULL extracted text (may contain OCR errors).

EXTRACTION RULES (search ENTIRE text, handle OCR errors):
1. Rating: Find rating number (4, 4.3, 4.4, 3.5, 4.2) that appears:
   - BEFORE or AFTER star symbols (★, ⭐, ☆, *) - can be "4★" or "★4" or "4.3★"
   - Near "out of 5 stars" or "stars" text
   - Can be single digit with star: "4★", "4 ★", "★4"
   - Can be decimal: "4.3", "4 3", "4-3" (OCR may split decimal)
   - Rating range: 0.0 to 5.0
   - Look for numbers 0-5 near star symbols or ratings section

2. Ratings Count: Find number before "Ratings" or "ratings" text:
   - Pattern: "NUMBER Ratings" (e.g., "7,624 ratings", "7624 ratings", "7 624 ratings")
   - Remove commas and spaces: "7,624" → 7624
   - Look for large numbers (hundreds or thousands) near "ratings"

3. Reviews Count: Find number before "Reviews" or "reviews" text:
   - Pattern: "NUMBER Reviews" (e.g., "140 reviews", "205 reviews")
   - Can also be part of "NUMBER ratings and NUMBER reviews"

4. Review: Find customer review text:
   - Look after "reviews", "customer review", "verified purchase", customer names
   - Extract FIRST meaningful review sentence/paragraph
   - Clean OCR errors but preserve meaning
   - If no review text, use null

OUTPUT JSON:
{{"rating": <decimal_or_null>, "ratings_count": <integer_or_null>, "reviews_count": <integer_or_null>, "review": "<text_or_null>", "source": "ocr"}}

SPECIAL HANDLING:
- OCR text may have errors: "4 3" might be "4.3", "7624" might be "7 624" or "7,624"
- Search for variations: "out of 5", "stars", "ratings", "reviews"
- For Amazon: look for "4.3 out of 5 stars" and "7,624 ratings"
- Extract ANY numbers that look like ratings/reviews counts even if text is garbled

Examples:
Input: "Panasonic\n4.3 out of 5 stars\n7,624 ratings\nCustomer review: Excellent product."
Output: {{"rating": 4.3, "ratings_count": 7624, "reviews_count": null, "review": "Excellent product.", "source": "ocr"}}

Input: "Aroma\n4★\n3,34,015 Ratings & 17,504 Reviews\nProduct features"
Output: {{"rating": 4.0, "ratings_count": 334015, "reviews_count": 17504, "review": null, "source": "ocr"}}

Input: "4 3 stars\n7624 ratings\n140 reviews\nGreat quality monitor"
Output: {{"rating": 4.3, "ratings_count": 7624, "reviews_count": 140, "review": "Great quality monitor", "source": "ocr"}}

Input: "Price 6440\nProduct features\nNo ratings visible"
Output: {{"rating": null, "ratings_count": null, "reviews_count": null, "review": null, "source": "ocr"}}

Now extract from this FULL text (may have OCR errors):
{input_text}
"""

def run(url, use_dom_first=True, use_ocr_fallback=True):
    """
    Run the complete pipeline: capture page, extract text, and get review/rating.
    
    Args:
        url: The product page URL to process
        use_dom_first: Try DOM extraction first (more accurate)
        use_ocr_fallback: Use OCR if DOM fails or as fallback
    
    Returns:
        dict: Extracted review data with keys: rating, review, source
    """
    extracted_text = ""
    source = "unknown"
    
    # Try to extract rating from DOM attributes (for Flipkart/visual stars)
    dom_rating = None
    if use_dom_first:
        try:
            from scrape_dom import extract_rating_from_dom
            dom_rating = extract_rating_from_dom(url)
            if dom_rating:
                print(f"Found rating {dom_rating} from DOM attributes")
        except Exception as e:
            print(f"DOM rating extraction failed: {e}")
    
    # Try DOM extraction first (more accurate)
    if use_dom_first:
        try:
            print("Attempting DOM extraction...")
            extracted_text = fetch_dom_text(url)
            source = "dom"
            if len(extracted_text.strip()) < 50:
                print("DOM text too short, trying Playwright...")
                extracted_text = fetch_dom_with_playwright(url)
                source = "dom"
            
            # If we found rating in DOM, prepend it to extracted text
            if dom_rating:
                extracted_text = f"Rating: {dom_rating} stars\n{extracted_text}"
            
        except Exception as e:
            print(f"DOM extraction failed: {e}")
            use_ocr_fallback = True
    
    # OCR fallback
    if use_ocr_fallback or len(extracted_text.strip()) < 50:
        try:
            print("Attempting OCR extraction...")
            img_path = capture_fullpage(url, out_path="tmp_page.png")
            # try easyocr first, fall back to pytesseract
            extracted_text = ocr_easyocr(img_path, lang_list=['en'])
            source = "ocr"
            if len(extracted_text.strip()) < 50:
                print("EasyOCR text too short, trying pytesseract...")
                extracted_text = ocr_pytesseract(img_path)
                source = "ocr"
        except Exception as e:
            print(f"OCR extraction failed: {e}")
            if len(extracted_text.strip()) < 50:
                return {"rating": None, "ratings_count": None, "reviews_count": None, "review": None, "source": source, "error": str(e)}
    
    if len(extracted_text.strip()) < 10:
        return {"rating": None, "ratings_count": None, "reviews_count": None, "review": None, "source": source, "error": "Insufficient text extracted"}
    
    # Debug: print extracted text preview
    print(f"\nExtracted {len(extracted_text)} characters of text")
    print("Preview (first 1500 chars):")
    print(extracted_text[:1500])
    print("\nPreview (middle section - ratings/reviews usually here):")
    if len(extracted_text) > 2000:
        mid_start = len(extracted_text) // 3
        print(extracted_text[mid_start:mid_start+800])
    print("\nPreview (last 500 chars):")
    if len(extracted_text) > 500:
        print(extracted_text[-500:])
    print("...\n")
    
    # Try to extract rating/numbers using regex as fallback (before API call)
    import re
    # Start with DOM-extracted rating if available
    fallback_rating = dom_rating if dom_rating else None
    fallback_ratings_count = None
    fallback_reviews_count = None
    
    # Try to find rating: decimal number near "stars" or "out of 5"
    # Also handle cases like "4★" or "4 ★" (single digit with star symbol)
    # Also look for single digit (0-5) that appears before ratings count (not part of count)
    rating_patterns = [
        r'(\d+\.?\d*)\s*(?:out\s+of\s+5|stars?|★|⭐|☆)',  # "4.3 stars" or "4★"
        r'(\d+)\s*(?:★|⭐|☆)',  # "4★" or "4 ★" (single digit with star)
        r'(\d+\.?\d*)\s*(?:ou\s+or|out\s+of)\s*5',
        r'(\d+)\s*\.\s*(\d+)\s*(?:stars?|★|⭐)',
        r'\b([0-5])\s*(?:★|⭐|☆)',  # "4★" pattern (single digit 0-5 with star)
        # Try to find rating before ratings count - look for single digit (0-5) on same line or before large number
        r'(\b[0-5](?:\.\d)?)\s*\n?\s*(?=\d{2,}\s*Ratings)',  # "4" or "4.3" followed by large number and "Ratings"
        # Pattern: single digit 0-5 that appears before ratings text (context-based)
        r'(\b[0-5])\s+(?=\d{3,}\s*Ratings)',  # "4" followed by large number (3+ digits) and "Ratings"
    ]
    
    # Also check if there's a pattern like "4" near "Ratings" text (rating might be on same line)
    # Look for small number (0-5) near "Ratings" but not part of the count
    # This pattern looks for rating before/after Ratings count (e.g., "4.2 3,34,015 Ratings")
    ratings_line_match = re.search(r'(\b[0-5](?:\.\d)?)\s*.*?(\d{3,})\s*Ratings', extracted_text, re.IGNORECASE)
    if ratings_line_match and not fallback_rating:
        rating_candidate = float(ratings_line_match.group(1))
        if 0 <= rating_candidate <= 5:
            fallback_rating = rating_candidate
    
    # Also try reverse: look for rating after product name but before large numbers
    # Pattern: product text, then rating (0-5), then ratings count
    product_rating_match = re.search(r'\)\s*(\b[0-5](?:\.\d)?)\s*\n\s*(\d{3,})\s*Ratings', extracted_text, re.IGNORECASE)
    if product_rating_match and not fallback_rating:
        rating_candidate = float(product_rating_match.group(1))
        if 0 <= rating_candidate <= 5:
            fallback_rating = rating_candidate
    
    # Last resort: look for any decimal number 0-5 that appears on lines near "Ratings"
    # Extract lines around "Ratings" and check for rating pattern
    if not fallback_rating:
        lines = extracted_text.split('\n')
        for i, line in enumerate(lines):
            if 'ratings' in line.lower() or ('ratings' in line.lower() and 'reviews' in line.lower()):
                # Check previous 3 lines and current line for rating
                check_lines = lines[max(0, i-3):i+1]
                for check_line in check_lines:
                    # Look for decimal number 0-5 - be more flexible
                    # Try pattern: "4" or "4.2" that's not part of a larger number
                    decimal_match = re.search(r'(?<!\d)([0-5](?:\.\d{1,2})?)(?!\d)', check_line)
                    if decimal_match:
                        rating_val = float(decimal_match.group(1))
                        # Make sure it's not part of ratings count (should be < 6 and on a different part of line)
                        if 0 <= rating_val <= 5:
                            # Check if this number is NOT immediately before "ratings" (that would be count)
                            if not re.search(rf'{rating_val}\s*ratings?', check_line, re.IGNORECASE):
                                fallback_rating = rating_val
                                break
                if fallback_rating:
                    break
    # Only try regex patterns if we don't already have a DOM-extracted rating
    if not fallback_rating:
        for pattern in rating_patterns:
            match = re.search(pattern, extracted_text, re.IGNORECASE)
            if match:
                if len(match.groups()) == 2:
                    try:
                        num1 = int(match.group(1))
                        num2 = int(match.group(2))
                        if num1 <= 5 and num2 <= 9:  # Valid rating format (e.g., 4.3)
                            fallback_rating = float(f"{num1}.{num2}")
                        else:
                            fallback_rating = float(match.group(1))
                    except:
                        fallback_rating = float(match.group(1))
                else:
                    rating_val = float(match.group(1))
                    # Handle single digit ratings (like "4★")
                    # Skip 0.0 as it's likely not a real rating
                    if 0 < rating_val <= 5:
                        fallback_rating = rating_val
                    else:
                        continue  # Skip if invalid
                if fallback_rating and fallback_rating > 5:
                    fallback_rating = None
                if fallback_rating:
                    break
    
    # Try to find ratings count: number before "ratings"
    # Handle Indian number format: "3,34,015" (comma after 3 digits, then 2 digits)
    ratings_patterns = [
        r'(\d{1,2}(?:[,\.]\d{2})*(?:[,\.]\d{3})*)\s*rat(?:in|ir)?g?s?\b',  # "3,34,015 Ratings" (Indian format)
        r'(\d{1,3}(?:[,\.]\d{3})*)\s*rat(?:in|ir)?g?s?\b',  # "7,624 ratings" (standard format)
        r'(\d{2,})\s*rat(?:in|ir)?g?s?\b',  # "7624 ratings"
    ]
    for pattern in ratings_patterns:
        ratings_match = re.search(pattern, extracted_text, re.IGNORECASE)
        if ratings_match:
            num_str = ratings_match.group(1).replace(',', '').replace('.', '').replace(' ', '')
            if num_str.isdigit() and len(num_str) >= 2:  # At least 2 digits (likely a count)
                fallback_ratings_count = int(num_str)
                break
    
    # Try to find reviews count: number before "reviews"
    # Handle Indian number format: "17,504" 
    reviews_patterns = [
        r'(\d{1,2}(?:[,\.]\d{2})*(?:[,\.]\d{3})*)\s*reviews?\b',  # "17,504 Reviews" (Indian format)
        r'(\d{1,3}(?:[,\.]\d{3})*)\s*reviews?\b',  # "140 reviews" (standard format)
        r'(\d{1,})\s*reviews?\b',
    ]
    for pattern in reviews_patterns:
        reviews_match = re.search(pattern, extracted_text, re.IGNORECASE)
        if reviews_match:
            num_str = reviews_match.group(1).replace(',', '').replace('.', '').replace(' ', '')
            if num_str.isdigit():
                fallback_reviews_count = int(num_str)
                break
    
    # Compose prompt - use FULL text to extract all data
    # For Amazon, use more text to capture all content
    if "amazon" in url.lower():
        text_to_use = extracted_text[:8000] if len(extracted_text) > 8000 else extracted_text
    else:
        text_to_use = extracted_text[:6000] if len(extracted_text) > 6000 else extracted_text
    prompt = REVIEW_PROMPT_TEMPLATE.format(input_text=text_to_use)
    
    # Call model
    try:
        # Detect if we should use Mistral API based on token format
        import os
        api_key = os.environ.get("HF_TOKEN") or os.environ.get("MISTRAL_API_KEY")
        use_mistral = api_key and not api_key.startswith("hf_")
        
        if use_mistral:
            print("Calling Mistral API...")
        else:
            print("Calling Hugging Face model...")
        
        out = call_hf_inference(prompt, use_mistral_api=use_mistral)
        model_txt = extract_json_from_response(out, is_mistral=use_mistral)
        
        # Debug: print model response
        print(f"\nModel response preview (first 500 chars):")
        print(model_txt[:500])
        print("...\n")
        
        # Extract JSON from model output
        # First, try to extract from markdown code blocks
        code_block_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', model_txt, re.S)
        if code_block_match:
            json_match = code_block_match.group(1)
        else:
            # Try to find JSON object in the response
            json_match = re.search(r'\{[^{}]*"rating"[^{}]*"review"[^{}]*"source"[^{}]*\}', model_txt, re.S)
            if not json_match:
                # Try more flexible pattern
                json_match = re.search(r'\{.*?"rating".*?\}', model_txt, re.S)
            else:
                json_match = json_match.group(0)
        
        if json_match:
            try:
                # json_match might be a string or a match object
                json_str = json_match if isinstance(json_match, str) else json_match.group(0)
                j = json.loads(json_str)
                
                # Ensure review is a string, not an array
                if isinstance(j.get("review"), list):
                    # If review is an array, join it into a string
                    review_list = j["review"]
                    j["review"] = " ".join(str(r) for r in review_list if r) if review_list else None
                
                # Validate and clean rating
                if isinstance(j.get("rating"), str):
                    # Try to extract number from string
                    num_match = re.search(r'(\d+\.?\d*)', str(j["rating"]))
                    if num_match:
                        j["rating"] = float(num_match.group(1))
                        if j["rating"] > 5:
                            j["rating"] = j["rating"] / 10 if j["rating"] > 5 else j["rating"]
                    else:
                        j["rating"] = None
                elif j.get("rating") is not None:
                    j["rating"] = float(j["rating"])
                    if j["rating"] > 5:
                        j["rating"] = None
                
                # Validate and clean ratings_count
                if "ratings_count" in j:
                    if isinstance(j["ratings_count"], str):
                        # Remove commas and extract number
                        count_str = j["ratings_count"].replace(",", "").replace(" ", "")
                        num_match = re.search(r'(\d+)', count_str)
                        j["ratings_count"] = int(num_match.group(1)) if num_match else None
                    elif j["ratings_count"] is not None:
                        j["ratings_count"] = int(j["ratings_count"])
                
                # Validate and clean reviews_count
                if "reviews_count" in j:
                    if isinstance(j["reviews_count"], str):
                        # Remove commas and extract number
                        count_str = j["reviews_count"].replace(",", "").replace(" ", "")
                        num_match = re.search(r'(\d+)', count_str)
                        j["reviews_count"] = int(num_match.group(1)) if num_match else None
                    elif j["reviews_count"] is not None:
                        j["reviews_count"] = int(j["reviews_count"])
                
                j["source"] = source
                
                # Use fallback values if API returned nulls but we found something with regex/DOM
                if j.get("rating") is None and fallback_rating:
                    j["rating"] = fallback_rating
                if j.get("ratings_count") is None and fallback_ratings_count:
                    j["ratings_count"] = fallback_ratings_count
                if j.get("reviews_count") is None and fallback_reviews_count:
                    j["reviews_count"] = fallback_reviews_count
                
                return j
            except json.JSONDecodeError as e:
                print(f"JSON decode error: {e}")
        
        # Fallback: use regex-extracted values if available
        if fallback_rating or fallback_ratings_count or fallback_reviews_count:
            return {
                "rating": fallback_rating,
                "ratings_count": fallback_ratings_count,
                "reviews_count": fallback_reviews_count,
                "review": None,
                "source": source,
                "note": "Extracted using regex fallback (API parsing failed)"
            }
        
        # Final fallback: return nulls
        return {"rating": None, "ratings_count": None, "reviews_count": None, "review": None, "source": source, "error": "Could not parse model output"}
    except Exception as e:
        print(f"Model call failed: {e}")
        return {"rating": None, "review": None, "source": source, "error": str(e)}

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        url = sys.argv[1]
    else:
        url = "https://www.meesho.com/example-product-url"  # replace with actual URL
    
    print(f"Processing URL: {url}")
    res = run(url)
    print("\n" + "="*50)
    print("RESULT:")
    print("="*50)
    print(json.dumps(res, indent=2))

