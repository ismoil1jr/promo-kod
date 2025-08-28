import requests
from requests.auth import HTTPBasicAuth

# to'g'ri
# noto'g'ri
# bloklangan

SMS_GATEWAY_URL = "https://send.smsxabar.uz/broker-api/send"
LOGIN = "superbaraban"
PASSWORD = "oC%1Xq*№.)|*8q"
ORIGINATOR = "2600"  # sizning xizmat raqamingiz

def send_sms(phone,smm_text):
    
    request_body = {
            "messages": [
                {
                "recipient": phone,
                "message-id": "123456789",
                "sms": {
                    "originator": ORIGINATOR,
                    "content": {
                        "text": smm_text
                    }
                }
                }
            ]
        }
    response = requests.post(
        SMS_GATEWAY_URL,
        auth=HTTPBasicAuth(LOGIN, PASSWORD),
        json=request_body  # use json=... if API expects JSON
        # data=data  # use data=... if API expects form-data
    )
    if response.status_code == 200:
        print("✅ Success:", response.json())
    else:
        print("❌ Failed:", response.status_code, response.text)






