# Meesho Product Review Extraction Pipeline

This project extracts customer reviews and ratings from product pages using OCR and LLM-based text extraction.

## Features

- **Screenshot Capture**: Full-page screenshots using Playwright
- **OCR Extraction**: Text extraction using both EasyOCR and pytesseract
- **DOM Scraping**: Optional DOM-based text extraction (more accurate)
- **LLM Processing**: Uses Hugging Face Inference API (Mistral/Mixtral) to extract structured review data

## Requirements

### System Requirements

**Ubuntu/Mac/Windows WSL:**

- Python 3.9+
- Tesseract OCR

#### Installing Tesseract

**Ubuntu:**
```bash
sudo apt update
sudo apt install -y tesseract-ocr libtesseract-dev
```

**Mac (with Homebrew):**
```bash
brew install tesseract
```

**Windows:**
Download and install from: https://github.com/UB-Mannheim/tesseract/wiki

### Python Setup

1. Create virtual environment:
```bash
python -m venv venv
```

2. Activate virtual environment:

**Windows:**
```bash
venv\Scripts\activate
```

**Linux/Mac:**
```bash
source venv/bin/activate
```

3. Install Python packages:
```bash
pip install -r requirements.txt
```

4. Install Playwright browsers:
```bash
python -m playwright install
```

## Configuration

### Hugging Face API Token

Set your Hugging Face API token as an environment variable:

**Windows (PowerShell):**
```powershell
$env:HF_TOKEN="hf_your_token_here"
```

**Windows (CMD):**
```cmd
set HF_TOKEN=hf_your_token_here
```

**Linux/Mac:**
```bash
export HF_TOKEN="hf_your_token_here"
```

To get your token:
1. Go to https://huggingface.co/settings/tokens
2. Create a new token
3. Copy and set it as shown above

## Usage

### Basic Usage

**Option 1: Using helper script (recommended):**

**PowerShell:**
```powershell
.\run_pipeline.ps1 "https://www.meesho.com/your-product-url"
```

**Command Prompt:**
```cmd
run_pipeline.bat "https://www.meesho.com/your-product-url"
```

**Option 2: Manual setup:**

Set the API token and run:
```powershell
# PowerShell
$env:HF_TOKEN="YXzyDmU7DWCCn2ehudOJS4V6QRef1mf4"
python pipeline.py "https://www.meesho.com/your-product-url"
```

```cmd
# Command Prompt
set HF_TOKEN=YXzyDmU7DWCCn2ehudOJS4V6QRef1mf4
python pipeline.py "https://www.meesho.com/your-product-url"
```

### Individual Components

#### 1. Capture Screenshot
```bash
python capture.py
```
(Edit the URL in `capture.py` before running)

#### 2. Extract Text with OCR
```bash
python ocr.py
```
(Ensure `product_page.png` exists)

#### 3. Extract Text from DOM
```bash
python scrape_dom.py
```
(Edit the URL in `scrape_dom.py` before running)

#### 4. Test Model Call
```bash
python call_model_hf.py
```

## Output Format

The pipeline returns a JSON object with the following structure:

```json
{
  "rating": 4.5,
  "review": "Great quality product, arrived on time.",
  "source": "ocr"
}
```

If no review is found:
```json
{
  "rating": null,
  "review": null,
  "source": "ocr"
}
```

## Project Structure

```
.
├── requirements.txt          # Python dependencies
├── capture.py               # Screenshot capture with Playwright
├── ocr.py                   # OCR text extraction (pytesseract & easyocr)
├── scrape_dom.py            # DOM-based text extraction
├── call_model_hf.py         # Hugging Face API integration
├── pipeline.py              # End-to-end pipeline
└── README.md                # This file
```

## How It Works

1. **Capture**: Takes a full-page screenshot of the product page using Playwright
2. **Extract**: Tries DOM extraction first (more accurate), falls back to OCR if needed
3. **Process**: Sends extracted text to Hugging Face LLM with a structured prompt
4. **Parse**: Extracts JSON from model response with rating and review

## Tips for Better Accuracy

1. **Crop to Review Area**: If possible, crop screenshots to the review section before OCR
2. **Use DOM First**: DOM extraction is more accurate than OCR when available
3. **Preprocess**: For OCR, preprocessing images (contrast, denoising) can improve results
4. **Model Selection**: You can change the model in `call_model_hf.py` if needed

## Troubleshooting

### Tesseract Not Found
- Ensure Tesseract is installed and in your PATH
- On Windows, you may need to set `pytesseract.pytesseract.tesseract_cmd` in code

### Playwright Browser Issues
- Run: `python -m playwright install chromium`

### Hugging Face API Errors
- Check your API token is set correctly
- Verify you have API access to the model
- Check rate limits and retry logic

### OCR Accuracy Issues
- Try EasyOCR first (usually better for mixed fonts)
- Preprocess images for better results
- Consider cropping to specific areas

## License

This project is provided as-is for educational purposes.

