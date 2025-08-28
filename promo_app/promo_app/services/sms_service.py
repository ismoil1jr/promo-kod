import requests
import xml.etree.ElementTree as ET


class SMSService:
    def __init__(self, api_url, login, password):
        self.api_url = api_url
        self.login = login
        self.password = password

    def build_xml(self, messages):
        """
        messages -> [
            {"recipient": "+998901112233", "message_id": "00001", "text": "707DOTAS"},
            {"recipient": "+998907777777", "message_id": "00002", "text": "PROMO2025"},
        ]
        """
        root = ET.Element("messages")

        # Authentication
        auth = ET.SubElement(root, "authentication")
        ET.SubElement(auth, "username").text = self.login
        ET.SubElement(auth, "password").text = self.password

        # Messages
        for msg in messages:
            message = ET.SubElement(root, "message")
            ET.SubElement(message, "recipient").text = msg["recipient"]
            ET.SubElement(message, "message-id").text = msg["message_id"]

            sms = ET.SubElement(message, "sms")
            ET.SubElement(sms, "originator").text = "2600"
            content = ET.SubElement(sms, "content")
            ET.SubElement(content, "text").text = msg["text"]

        return ET.tostring(root, encoding="utf-8", xml_declaration=True)

    def send_sms(self, messages: list):
        """
        messages parametrlari bilan SMS yuboradi
        """
        xml_payload = self.build_xml(messages)

        headers = {
            "Content-Type": "application/xml; charset=UTF-8"
        }

        response = requests.post(self.api_url, data=xml_payload, headers=headers)

        if response.status_code == 200:
            return {
                "status": "success",
                "response_text": response.text
            }
        else:
            return {
                "status": "error",
                "code": response.status_code,
                "response_text": response.text
            }


if __name__ == "__main__":
    # API sozlamalari
    API_URL = "https://send.smsxabar.uz/broker-api/send"
    LOGIN = "superbaraban"
    PASSWORD = "oC%1Xq*№.)|*8q"

    sms_service = SMSService(API_URL, LOGIN, PASSWORD)

    # SMS yuborish
    messages = [
        {"recipient": "+998901112233", "message_id": "00001", "text": "707DOTAS"},
        {"recipient": "+998907777777", "message_id": "00002", "text": "PROMO2025"},
        {"recipient": "+998933334455", "message_id": "00003", "text": "AKSIYA999"},
    ]

    result = sms_service.send_sms(messages)
    print(result)
