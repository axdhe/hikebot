from urllib.parse import quote_plus

from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from twilio.twiml.messaging_response import MessagingResponse

from db import (
    add_emergency_contact,
    clear_emergency_contacts,
    delete_code,
    generate_link_code,
    init_db,
    is_linked,
    link_phone,
    list_linked_numbers_with_contacts,
    list_recent_codes,
    unlink_code,
)
from sos import confirm_sos, start_sos
from utils import format_fc_response, format_wx_response, parse_message
from weather import geocode_location, get_weather

init_db()


def render_test_page(latest_code=None, message=None):
    recent_codes = list_recent_codes()
    linked_numbers = list_linked_numbers_with_contacts()
    code_rows = []
    linked_rows = []

    for entry in recent_codes:
        status = "unused"
        unlink_form = ""
        delete_form = (
            "<form method='post' action='/test/delete'>"
            f"<input type='hidden' name='code' value='{entry['code']}'>"
            "<button type='submit'>Delete code</button>"
            "</form>"
        )
        if entry["used_at"]:
            status = f"used by {entry['linked_phone']}"
            unlink_form = (
                "<form method='post' action='/test/unlink'>"
                f"<input type='hidden' name='code' value='{entry['code']}'>"
                "<button type='submit'>Unlink</button>"
                "</form>"
            )

        code_rows.append(
            "<tr>"
            f"<td>{entry['code']}</td>"
            f"<td>{entry['created_at']}</td>"
            f"<td>{status}</td>"
            f"<td>{unlink_form or '-'}</td>"
            f"<td>{delete_form}</td>"
            "</tr>"
        )

    for entry in linked_numbers:
        contacts = ", ".join(entry["contacts"]) if entry["contacts"] else "-"
        linked_rows.append(
            "<tr>"
            f"<td>{entry['phone']}</td>"
            f"<td>{entry['code']}</td>"
            f"<td>{entry['linked_at']}</td>"
            f"<td>{contacts}</td>"
            "</tr>"
        )

    latest_block = ""
    if latest_code:
        latest_block = f"<p><strong>New code:</strong> {latest_code}</p>"

    message_block = ""
    if message:
        message_block = f"<p><strong>{message}</strong></p>"

    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <title>Hikebot Link Codes</title>
      <style>
        body {{ font-family: Arial, sans-serif; margin: 2rem; max-width: 1000px; }}
        .actions {{ display: flex; gap: 1rem; margin: 1rem 0; }}
        button {{ padding: 0.7rem 1rem; font-size: 1rem; }}
        table {{ border-collapse: collapse; width: 100%; margin-top: 1.5rem; }}
        th, td {{ border: 1px solid #ccc; padding: 0.6rem; text-align: left; vertical-align: top; }}
        th {{ background: #f3f3f3; }}
        form {{ margin: 0; }}
      </style>
    </head>
    <body>
      <h1>Hikebot admin</h1>
      <p>Generate a one-time code here, then text <code>LINK &lt;code&gt;</code> from the phone that should be allowed to use the bot.</p>
      <p>Emergency contacts are managed by the linked user through SMS with <code>CONTACTS &lt;number&gt;</code> and <code>CLEARCONTACTS</code>. Unlinking remains website-only.</p>
      <div class="actions">
        <form method="post" action="/test">
          <button type="submit">Generate code</button>
        </form>
        <form method="get" action="/test">
          <button type="submit">Refresh</button>
        </form>
      </div>
      {message_block}
      {latest_block}
      <h2>Codes</h2>
      <table>
        <thead>
          <tr><th>Code</th><th>Created</th><th>Status</th><th>Unlink</th><th>Delete</th></tr>
        </thead>
        <tbody>
          {''.join(code_rows) or '<tr><td colspan="5">No codes generated yet.</td></tr>'}
        </tbody>
      </table>
      <h2>Linked numbers and emergency contacts</h2>
      <table>
        <thead>
          <tr><th>Linked number</th><th>Code</th><th>Linked at</th><th>Emergency contacts</th></tr>
        </thead>
        <tbody>
          {''.join(linked_rows) or '<tr><td colspan="4">No linked numbers yet.</td></tr>'}
        </tbody>
      </table>
    </body>
    </html>
    """


def handle_request(user_id: str, incoming_msg: str) -> str:
    if not incoming_msg:
        return "Empty message"

    command, data = parse_message(incoming_msg)

    if command == "LINK":
        result = link_phone(user_id, data)
        if "error" in result:
            return result["error"]
        return "Number linked. Access granted. Send COMMANDS for a list of commands."

    if command == "LINK_ERROR":
        return "Invalid LINK command. Send LINK <code>"

    if not is_linked(user_id):
        return "Access denied. Text LINK <code> from your linked phone number."

    if command == "CONTACTS":
        result = add_emergency_contact(user_id, data)
        if "error" in result:
            return result["error"]
        return f"Emergency contact assigned. {result['remaining']} contacts left"

    if command == "CONTACTS_ERROR":
        return "Invalid CONTACTS command. Send CONTACTS <number>"

    if command == "CLEARCONTACTS":
        result = clear_emergency_contacts(user_id)
        return f"Emergency contacts cleared. Removed {result['cleared']} contact(s)."

    if command == "YES":
        return confirm_sos(user_id)

    if command == "SOS":
        return start_sos(user_id)

    if command in {"WX", "FC"}:
        geocoded = geocode_location(data)
        if "error" in geocoded:
            return geocoded["error"]

        weather = get_weather(geocoded)
        if "error" in weather:
            return f"Weather error: {weather['error']}"

        if command == "WX":
            return format_wx_response(weather)
        return format_fc_response(weather)

    if command == "COMMANDS":
        return (
            "Commands:\n"
            "LINK <code>\n"
            "CONTACTS <number>\n"
            "CLEARCONTACTS\n"
            "WX <place name>\n"
            "FC <place name>\n"
            "SOS"
        )

    if command == "WX_ERROR":
        return "Invalid WX command. Send WX <place name>"

    if command == "FC_ERROR":
        return "Invalid FC command. Send FC <place name>"

    return "Unknown command. Send COMMANDS"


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


@app.get("/", response_class=HTMLResponse)
def home():
    return "<h1>Hikebot running</h1><p>Open <a href='/test'>/test</a> to manage link codes.</p>"


@app.get("/test", response_class=HTMLResponse)
def test_page(code: str | None = None, message: str | None = None):
    return render_test_page(latest_code=code, message=message)


@app.post("/test")
def create_test_code():
    new_code = generate_link_code()
    return RedirectResponse(url=f"/test?code={quote_plus(new_code)}", status_code=303)


@app.post("/test/unlink")
def unlink_from_test_page(code: str = Form(...)):
    result = unlink_code(code)
    message = result.get("error") or f"Unlinked {result['phone']} from {result['code']}"
    return RedirectResponse(url=f"/test?message={quote_plus(message)}", status_code=303)


@app.post("/test/delete")
def delete_from_test_page(code: str = Form(...)):
    result = delete_code(code)
    if "error" in result:
        message = result["error"]
    elif result["phone"]:
        message = f"Deleted code {result['code']} and removed {result['phone']}"
    else:
        message = f"Deleted code {result['code']}"
    return RedirectResponse(url=f"/test?message={quote_plus(message)}", status_code=303)
