import os

from dotenv import load_dotenv
from twilio.rest import Client

from db import clear_sos_pending, create_sos_pending, get_emergency_contacts, has_sos_pending

load_dotenv()


def get_twilio_client():
    account_sid = os.getenv("TWILIO_ACCOUNT_SID")
    auth_token = os.getenv("TWILIO_AUTH_TOKEN")
    from_number = os.getenv("TWILIO_PHONE_NUMBER")

    if not account_sid or not auth_token or not from_number:
        return None, from_number

    return Client(account_sid, auth_token), from_number


def send_sos_alerts(user_phone):
    contacts = get_emergency_contacts(user_phone)
    if not contacts:
        return {"error": "No emergency contacts assigned. Send CONTACTS <number> first."}

    client, from_number = get_twilio_client()
    if client is None or not from_number:
        return {"error": "SOS messaging is not configured. Set Twilio outbound credentials and call emergency services now."}

    failures = []
    body = (
        f"Hikebot SOS: {user_phone} has triggered an SOS. "
        "Try to contact them now. Hikebot cannot contact emergency services. "
        "Call local emergency services immediately if urgent help is needed."
    )

    for contact in contacts:
        try:
            client.messages.create(
                body=body,
                from_=from_number,
                to=contact,
            )
        except Exception as exc:
            failures.append(f"{contact}: {exc}")

    if failures:
        return {"error": "Failed to notify all emergency contacts."}

    return {"sent": len(contacts)}


def start_sos(user_phone):
    contacts = get_emergency_contacts(user_phone)
    if not contacts:
        return "No emergency contacts assigned. Send CONTACTS <number> first."

    create_sos_pending(user_phone)
    return "Confirm SOS? Reply YES. Also call emergency services now because Hikebot cannot do this for you."


def confirm_sos(user_phone):
    if not has_sos_pending(user_phone):
        return "Send SOS to begin."

    clear_sos_pending(user_phone)
    result = send_sos_alerts(user_phone)
    if "error" in result:
        return f"{result['error']} Call emergency services now."
    return f"SOS sent to {result['sent']} emergency contact(s). Call emergency services now. Hikebot cannot do this for you."
