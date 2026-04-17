"""
services/sms_service.py
Real SMS alerts via Twilio or Fast2SMS (India).
Configure credentials in .env file.
"""
import os
import requests
from dotenv import load_dotenv

load_dotenv()

TWILIO_SID    = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_TOKEN  = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM   = os.getenv("TWILIO_FROM_NUMBER", "")
FAST2SMS_KEY  = os.getenv("FAST2SMS_API_KEY", "")


def send_sms_twilio(to: str, message: str) -> dict:
    """Send SMS via Twilio. Requires TWILIO_* env vars."""
    if not all([TWILIO_SID, TWILIO_TOKEN, TWILIO_FROM]):
        return {"success": False, "error": "Twilio credentials not configured in .env"}

    try:
        from twilio.rest import Client
        client = Client(TWILIO_SID, TWILIO_TOKEN)
        msg = client.messages.create(body=message, from_=TWILIO_FROM, to=to)
        return {"success": True, "sid": msg.sid}
    except ImportError:
        return {"success": False, "error": "twilio package not installed. Run: pip install twilio"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def send_sms_fast2sms(mobile: str, message: str) -> dict:
    """Send SMS via Fast2SMS (India). Requires FAST2SMS_API_KEY env var."""
    if not FAST2SMS_KEY:
        return {"success": False, "error": "FAST2SMS_API_KEY not configured in .env"}
    try:
        url = "https://www.fast2sms.com/dev/bulkV2"
        payload = {
            "route": "q",
            "message": message,
            "language": "english",
            "flash": 0,
            "numbers": mobile,
        }
        headers = {"authorization": FAST2SMS_KEY}
        r = requests.post(url, json=payload, headers=headers, timeout=10)
        res = r.json()
        if res.get("return"):
            return {"success": True, "request_id": res.get("request_id")}
        return {"success": False, "error": res.get("message", "Unknown error")}
    except Exception as e:
        return {"success": False, "error": str(e)}


def send_alert(mobile: str, alert_type: str, details: str, lang: str = "en") -> dict:
    """
    Send a formatted agricultural alert. Tries Fast2SMS first (India),
    then Twilio as fallback.
    """
    templates = {
        "rain_warning": {
            "en": f"🌧 AGRI ALERT: Heavy rain forecast in your area. {details}. Protect crops & check drainage.",
            "ta": f"🌧 விவசாய எச்சரிக்கை: உங்கள் பகுதியில் மழை வரும். {details}. பயிரை பாதுகாக்கவும்.",
        },
        "disease_risk": {
            "en": f"⚠️ DISEASE ALERT: High disease risk detected. {details}. Inspect and spray preventively.",
            "ta": f"⚠️ நோய் எச்சரிக்கை: நோய் ஆபத்து கண்டறியப்பட்டது. {details}. உடனே சரிபாருங்கள்.",
        },
        "irrigation_reminder": {
            "en": f"💧 IRRIGATION: Low moisture levels detected. {details}. Water your crops today.",
            "ta": f"💧 நீர்ப்பாசனம்: மண்ணில் ஈரம் குறைவாக உள்ளது. {details}. இன்று நீர் பாய்ச்சவும்.",
        },
        "yield_warning": {
            "en": f"📉 YIELD WARNING: Below-average yield predicted. {details}. Consider soil amendments.",
            "ta": f"📉 மகசூல் எச்சரிக்கை: குறைந்த மகசூல் எதிர்பார்க்கப்படுகிறது. {details}.",
        },
    }

    t = templates.get(alert_type, {})
    message = t.get(lang, t.get("en", f"AGRI ALERT: {details}"))

    # Try Fast2SMS (India) first
    if FAST2SMS_KEY:
        return send_sms_fast2sms(mobile, message)
    # Fallback to Twilio
    return send_sms_twilio(mobile, message)
