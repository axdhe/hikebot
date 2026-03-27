from utils import parse_message, format_response
from weather import get_weather
from sos import handle_sos

user_state = {}

def handle_request(user_id: str, incoming_msg: str) -> str:
    if not incoming_msg:
        return "Empty message"

    command, data = parse_message(incoming_msg)

    state = user_state.get(user_id, {})

    if command == "LOC":
        state["location"] = data
        user_state[user_id] = state
        return f"Location set to {data}"

    elif command == "WEATHER":
        if "location" not in state:
            return "Send LOC <lat,long> first"
        
        weather = get_weather(state["location"])
        if "error" in weather:
            return f"Weather error: {weather['error']}"

        return format_response(weather)

    elif command == "YES":
        return handle_sos(user_id, incoming_msg)

    elif command == "SOS":
        return handle_sos(user_id, incoming_msg)

    elif command == "HELP":
        return "Commands: LOC <lat,long>, WEATHER, SOS"

    return "Unknown command. Send HELP"


from fastapi import FastAPI, Form
from fastapi.responses import Response
from twilio.twiml.messaging_response import MessagingResponse

app = FastAPI()

@app.post("/sms")
async def sms_reply(
    Body: str = Form(...),
    From: str = Form(...)
):
    response_text = handle_request(From, Body)

    resp = MessagingResponse()
    resp.message(response_text)

    return Response(content=str(resp), media_type="application/xml")


@app.get("/")
def home():
    return {"status": "running"}