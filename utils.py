def parse_message(msg: str):
    msg = msg.strip().upper()

    if not msg:
        return "UNKNOWN", None

    if msg.startswith("LOC"):
        try:
            coords = msg.split(" ")[1]
            lat, lon = coords.split(",")
            return "LOC", (float(lat), float(lon))
        except:
            return "ERROR", None

    if msg == "YES":
        return "YES", None

    if "WEATHER" in msg:
        return "WEATHER", None

    if "SOS" in msg:
        return "SOS", None

    if "HELP" in msg:
        return "HELP", None

    return "UNKNOWN", None


def format_response(w):
    return (
        f"Temp: {w['temp']}°C\n"
        f"Wind: {w['wind']} km/h\n"
        f"Rain: {w['rain']}%\n"
        f"Risk: {w['risk']}"
    )