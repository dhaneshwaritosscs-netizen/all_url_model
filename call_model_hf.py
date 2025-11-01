import os
import requests
import json

HF_TOKEN = os.environ.get("HF_TOKEN")  # set this in your shell
MISTRAL_API_KEY = os.environ.get("MISTRAL_API_KEY") or os.environ.get("HF_TOKEN")  # Support both
MODEL = "mistralai/Mistral-7B-Instruct-v0.2"  # <--- replace with correct model id or mixtral id

def call_mistral_api(prompt: str, max_retries: int = 3):
    """
    Call Mistral API directly.
    
    Args:
        prompt: The prompt to send to the model
        max_retries: Maximum number of retry attempts
    
    Returns:
        dict: Response from the API
    """
    if not MISTRAL_API_KEY:
        raise ValueError("MISTRAL_API_KEY or HF_TOKEN environment variable is not set.")
    
    url = "https://api.mistral.ai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {MISTRAL_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "mistral-medium",  # or "mistral-small", "mistral-large"
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "max_tokens": 256
    }
    
    for attempt in range(max_retries):
        try:
            r = requests.post(url, headers=headers, json=payload, timeout=60)
            r.raise_for_status()
            return r.json()
        except requests.exceptions.RequestException as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                print(f"Request failed, retrying in {wait_time} seconds... (attempt {attempt + 1}/{max_retries})")
                import time
                time.sleep(wait_time)
            else:
                raise

def call_hf_inference(prompt: str, model: str = MODEL, max_retries: int = 3, use_mistral_api=False):
    """
    Call Hugging Face Inference API or Mistral API with retry logic.
    
    Args:
        prompt: The prompt to send to the model
        model: Model ID to use (for HF API)
        max_retries: Maximum number of retry attempts
        use_mistral_api: If True, use Mistral API directly instead of HF
    
    Returns:
        dict: Response from the API
    """
    # Try Mistral API first if key format suggests it or explicitly requested
    if use_mistral_api or (MISTRAL_API_KEY and not MISTRAL_API_KEY.startswith("hf_")):
        try:
            return call_mistral_api(prompt, max_retries)
        except Exception as e:
            print(f"Mistral API call failed: {e}, trying HF API...")
    
    if not HF_TOKEN:
        raise ValueError("HF_TOKEN environment variable is not set. Please set it with: export HF_TOKEN='hf_...'")
    
    url = f"https://api-inference.huggingface.co/models/{model}"
    headers = {"Authorization": f"Bearer {HF_TOKEN}", "Content-Type": "application/json"}
    payload = {"inputs": prompt, "parameters": {"max_new_tokens": 256, "temperature": 0.0}}
    
    for attempt in range(max_retries):
        try:
            r = requests.post(url, headers=headers, json=payload, timeout=60)
            r.raise_for_status()
            return r.json()
        except requests.exceptions.RequestException as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # exponential backoff
                print(f"Request failed, retrying in {wait_time} seconds... (attempt {attempt + 1}/{max_retries})")
                import time
                time.sleep(wait_time)
            else:
                raise

def extract_json_from_response(resp, is_mistral=False):
    """
    Extract JSON from API response (Hugging Face or Mistral).
    
    Args:
        resp: Response from API
        is_mistral: Whether this is a Mistral API response
    
    Returns:
        str: Extracted text from the response
    """
    if is_mistral:
        # Mistral API response format
        if isinstance(resp, dict):
            choices = resp.get("choices", [])
            if choices and len(choices) > 0:
                generated = choices[0].get("message", {}).get("content", "")
                return generated
        return str(resp)
    else:
        # Hugging Face API response format
        if isinstance(resp, list):
            if len(resp) > 0:
                if isinstance(resp[0], dict):
                    generated = resp[0].get("generated_text") or resp[0].get("text") or str(resp[0])
                else:
                    generated = str(resp[0])
            else:
                generated = str(resp)
        elif isinstance(resp, dict):
            generated = resp.get("generated_text") or resp.get("text") or str(resp)
        else:
            generated = str(resp)
        return generated

if __name__ == "__main__":
    # Example prompt
    prompt = """You are given raw text extracted from a product web page (OCR). Extract the main customer review and the rating for that review. Return ONLY a single JSON object with keys:
- rating: a number from 0 to 5 or null if not present
- review: the review text or null if not present
- source: "ocr" or "dom" (where text came from)

If multiple ratings/reviews are present, return the most prominent review (e.g., topmost review). If none found, set rating and review to null.

Example input:
Product: T-Shirt
Price: ₹299
Customer Review: "Great quality, fits well"
Rating: 4.5/5

Output (exact JSON):
{"rating": 4.5, "review": "Great quality, fits well", "source": "ocr"}
"""
    
    try:
        resp = call_hf_inference(prompt)
        generated = extract_json_from_response(resp)
        print("Response:", generated)
    except Exception as e:
        print(f"Error: {e}")

