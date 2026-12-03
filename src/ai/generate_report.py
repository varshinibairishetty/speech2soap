from google import genai
import os
import json
import re
import time

from dotenv import load_dotenv
from pathlib import Path


# This file analyzes doctor-patient conversation transcripts
# and generates SOAP sections and a clinical summary.

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

BASE_DIR = Path(__file__).resolve().parent.parent

OUTPUT_DIR = BASE_DIR / "data/processed/clinical_reports_test"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


SYSTEM_PROMPT = """
You are an advanced clinical NLP system.

Analyze the doctor-patient conversation and generate structured clinical documentation.

Return STRICT VALID JSON ONLY.

Required JSON format:

{
  "soap": {
    "subjective": [],
    "objective": [],
    "assessment": [],
    "plan": []
  },

  "clinical_report": {
    "diagnosis": [
      {
        "name": "",
        "icd_code": ""
      }
    ],

    "treatment_plan": [],

    "medications": [
      {
        "name": "",
        "dosage": "",
        "frequency": "",
        "duration": ""
      }
    ],

    "follow_up_tasks": [],

    "allergies": [],

    "key_findings": []
  },

  "entities": {
    "symptoms": [],
    "diagnosis": [],
    "medications": [],
    "duration": []
  },

  "summary": ""
}

Rules:

- Return ONLY valid JSON
- No markdown
- No explanations
- No extra text
- Keep SOAP entries concise
- Avoid duplicates
- Summary must be short and clinical
- If information is not mentioned:
  - arrays must be []
  - strings must be ""
- Do not invent diagnoses, medications, ICD codes, allergies, or follow-up tasks
- Extract only explicitly stated or strongly implied clinical information
"""


def clean_text(text):
    text = re.sub(r"<.*?>", "", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def generate_clinical_report(transcript_path: Path | str) -> dict:
    transcript_path = Path(transcript_path)

    print(f"Generating report: {transcript_path.name}")

    # Load merged transcript
    with open(transcript_path, "r", encoding="utf-8") as f:
        segments = json.load(f)

    # Convert JSON transcript into dialogue text
    dialogue_text = ""

    for segment in segments:
        speaker = segment.get("speaker", "UNKNOWN")
        text = segment.get("text", "").strip()

        if not text:
            continue

        dialogue_text += f"{speaker}: {text}\n"

    dialogue_text = clean_text(dialogue_text)

    USER_PROMPT = f"""
Analyze this clinical conversation.

Conversation:
{dialogue_text}
"""

    # Generate clinical report.
    # Retry because Gemini can temporarily return 503 UNAVAILABLE
    # when the model is under high demand.
    max_retries = 4

    for attempt in range(max_retries):
        try:
            print(
                f"Calling Gemini "
                f"(attempt {attempt + 1}/{max_retries})..."
            )

            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=f"{SYSTEM_PROMPT}\n\n{USER_PROMPT}",
            )

            break

        except Exception as e:
            print(
                f"Gemini request failed "
                f"(attempt {attempt + 1}/{max_retries}): {e}"
            )

            # No retries left
            if attempt == max_retries - 1:
                raise

            # Exponential backoff:
            # 2 seconds -> 4 seconds -> 8 seconds
            wait_time = 2 ** (attempt + 1)

            print(f"Retrying in {wait_time} seconds...")

            time.sleep(wait_time)

    # Gemini request succeeded but returned no text
    if not response.text:
        raise ValueError("Empty response from Gemini")

    raw_text = response.text.strip()

    # Robust JSON block extraction
    if "```json" in raw_text:
        raw_text = raw_text.split("```json")[1].split("```")[0].strip()

    elif "```" in raw_text:
        raw_text = raw_text.split("```")[1].split("```")[0].strip()

    else:
        raw_text = raw_text.strip()

    # Convert Gemini JSON string into Python dictionary
    clinical_output = json.loads(raw_text)

    return clinical_output