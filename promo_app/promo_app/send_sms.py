import requests
from requests.exceptions import RequestException, Timeout
import base64
# to'g'ri
# noto'g'ri
# bloklangan

SMS_GATEWAY_URL = "https://send.smsxabar.uz/broker-api/send"
LOGIN = "superbaraban"
PASSWORD = "oC%1Xq*№.)|*8q"
ORIGINATOR = "2600"  # sizning xizmat raqamingiz

def send_sms(phone: str, sms_text: str) -> dict:
    """
    Send SMS via gateway with Basic Auth.
    Returns a dict with status, message, and optional response.
    """

    request_body = {
        "messages": [
            {
                "recipient": phone,
                "message-id": "123456789",  # you may want to make this dynamic
                "sms": {
                    "originator": ORIGINATOR,
                    "content": {
                        "text": sms_text
                    }
                }
            }
        ]
    }

    # Encode login:password with UTF-8 for Basic Auth
    credentials = f"{LOGIN}:{PASSWORD}"
    token = base64.b64encode(credentials.encode("utf-8")).decode("utf-8")

    headers = {
        "Authorization": f"Basic {token}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            SMS_GATEWAY_URL,
            headers=headers,
            json=request_body,
            timeout=10  # fail if gateway doesn’t respond in 10s
        )
        response.raise_for_status()  # raise exception for 4xx/5xx

        return {
            "success": True,
            "status_code": response.status_code,
            "response": response.json() if response.headers.get("content-type") == "application/json" else response.text
        }

    except Timeout:
        return {
            "success": False,
            "error": "Request timed out"
        }
    except RequestException as e:
        return {
            "success": False,
            "error": str(e),
            "response": getattr(e.response, "text", None)
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Unexpected error: {str(e)}"
        }






