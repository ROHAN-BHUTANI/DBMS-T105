# ai_utils.py
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def summarize_complaint(complaint_text):
    if not complaint_text.strip():
        return "No complaint details provided."
    prompt = f"Summarize this citizen complaint briefly and clearly:\n\n{complaint_text}"
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a helpful assistant summarizing citizen grievances."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
        )
        summary = response.choices[0].message.content.strip()
        return summary
    except Exception as e:
        return f"[Error summarizing complaint: {e}]"
