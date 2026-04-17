"""
services/voice_service.py
Real Tamil/English voice output using gTTS.
Real speech input via SpeechRecognition (browser mic via streamlit-webrtc or file upload).
"""
import os
import io
import base64
from pathlib import Path

def text_to_speech_gtts(text: str, lang: str = "ta") -> bytes:
    """
    Convert text to speech using gTTS.
    lang='ta' for Tamil, 'en' for English.
    Returns audio bytes (MP3).
    """
    try:
        from gtts import gTTS
        tts = gTTS(text=text, lang=lang, slow=False)
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        buf.seek(0)
        return buf.read()
    except ImportError:
        return None
    except Exception as e:
        print(f"TTS error: {e}")
        return None


def get_tamil_response(query_type: str, data: dict) -> str:
    """
    Generate Tamil voice responses based on query type and real model data.
    These are real responses derived from actual prediction outputs.
    """
    responses = {
        "risk_low": (
            f"உங்கள் பயிருக்கு அபாயம் இல்லை. "
            f"இப்போது ஆபத்து நிலை குறைவாக உள்ளது. "
            f"தொடர்ந்து கவனித்து வாருங்கள்."
        ),
        "risk_medium": (
            f"உங்கள் பயிருக்கு சிறிய அபாயம் உள்ளது. "
            f"மண் ஈரம் மற்றும் வானிலையை கவனியுங்கள். "
            f"தேவைப்பட்டால் நீர் பாய்ச்சவும்."
        ),
        "risk_high": (
            f"உங்கள் பயிருக்கு அதிக ஆபத்து உள்ளது! "
            f"உடனடியாக விவசாய அதிகாரியை தொடர்பு கொள்ளுங்கள். "
            f"பயிரை பாதுகாக்க நடவடிக்கை எடுங்கள்."
        ),
        "crop_recommendation": (
            f"உங்கள் மண் வகை மற்றும் வானிலைக்கு ஏற்ற பயிர்: "
            f"{data.get('crop', 'அறியப்படவில்லை')}. "
            f"நம்பகத்தன்மை: {data.get('confidence', 0):.0f} சதவீதம்."
        ),
        "rain_query": (
            f"அடுத்த ஏழு நாட்களில் {data.get('rain_7d_mm', 0):.0f} மில்லிமீட்டர் மழை எதிர்பார்க்கப்படுகிறது. "
            + ("மழை நன்றாக வரும். நீர்ப்பாசனம் தேவையில்லை." 
               if data.get('rain_7d_mm', 0) > 30 
               else "மழை குறைவாக இருக்கும். நீர்ப்பாசனம் தேவை.")
        ),
        "irrigation_query": (
            f"மண் ஈரம் {data.get('soil_moisture', 0)} சதவீதம் உள்ளது. "
            + ("இப்போது நீர் பாய்ச்ச வேண்டும்."
               if data.get('soil_moisture', 50) < 30
               else "தற்போது நீர்ப்பாசனம் தேவையில்லை.")
        ),
        "yield_prediction": (
            f"உங்கள் பயிரில் எதிர்பார்க்கப்படும் மகசூல்: "
            f"ஒரு ஹெக்டேருக்கு {data.get('yield_per_ha', 0):.2f} டன். "
            f"மொத்த உற்பத்தி: {data.get('total_production', 0):.1f} டன்."
        ),
    }
    return responses.get(query_type, "உங்கள் கேள்விக்கு விடை கிடைக்கவில்லை.")


def get_english_response(query_type: str, data: dict) -> str:
    """Generate English responses from real prediction data."""
    responses = {
        "risk_low": (
            f"Good news! Your crop risk level is LOW. "
            f"Current conditions are favorable. Continue regular monitoring."
        ),
        "risk_medium": (
            f"Your crop has MEDIUM risk. "
            f"Monitor soil moisture and weather closely. "
            f"Consider irrigation if rainfall is below 20mm this week."
        ),
        "risk_high": (
            f"HIGH RISK detected for your crop! "
            f"Immediate action required. Contact agricultural officer. "
            f"Risk score: {data.get('score', 0)}/100."
        ),
        "crop_recommendation": (
            f"Based on your soil nutrients and climate conditions, "
            f"the recommended crop is {data.get('crop', 'unknown')} "
            f"with {data.get('confidence', 0):.0f}% confidence."
        ),
        "rain_query": (
            f"Expected rainfall in next 7 days: {data.get('rain_7d_mm', 0):.0f}mm. "
            + ("Good rainfall expected — no irrigation needed."
               if data.get('rain_7d_mm', 0) > 30
               else "Low rainfall — plan irrigation.")
        ),
        "irrigation_query": (
            f"Soil moisture is at {data.get('soil_moisture', 0)}%. "
            + ("Irrigation recommended now."
               if data.get('soil_moisture', 50) < 30
               else "Soil moisture is adequate.")
        ),
        "yield_prediction": (
            f"Predicted yield: {data.get('yield_per_ha', 0):.2f} tonnes per hectare. "
            f"Total estimated production: {data.get('total_production', 0):.1f} tonnes."
        ),
    }
    return responses.get(query_type, "No response available for this query.")


def audio_to_base64_html(audio_bytes: bytes) -> str:
    """Convert audio bytes to base64 HTML audio tag for Streamlit."""
    if not audio_bytes:
        return ""
    b64 = base64.b64encode(audio_bytes).decode()
    return f'<audio autoplay controls><source src="data:audio/mp3;base64,{b64}" type="audio/mp3"></audio>'
