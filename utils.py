def parse_message(msg: str):
    raw_msg = msg.strip()
    msg = raw_msg.upper()

    if not msg:
        return "UNKNOWN", None

    if msg.startswith("LINK"):
        parts = raw_msg.split(" ", 1)
        if len(parts) < 2 or not parts[1].strip():
            return "LINK_ERROR", None
        return "LINK", parts[1].strip()

    if msg.startswith("CONTACTS"):
        parts = raw_msg.split(" ", 1)
        if len(parts) < 2 or not parts[1].strip():
            return "CONTACTS_ERROR", None
        return "CONTACTS", parts[1].strip()

    if msg == "CLEARCONTACTS":
        return "CLEARCONTACTS", None

    if msg.startswith("WX"):
        parts = raw_msg.split(" ", 1)
        if len(parts) < 2 or not parts[1].strip():
            return "WX_ERROR", None
        return "WX", parts[1].strip()

    if msg.startswith("FC"):
        parts = raw_msg.split(" ", 1)
        if len(parts) < 2 or not parts[1].strip():
            return "FC_ERROR", None
        return "FC", parts[1].strip()

    if msg == "YES":
        return "YES", None

    if msg == "SOS":
        return "SOS", None

    if msg == "COMMANDS":
        return "COMMANDS", None

    return "UNKNOWN", None


def format_wx_response(w):
    current = w["current"]
    current_temp = "N/A" if current["temp"] is None else f"{round(current['temp'], 1)}C"
    current_rain = "N/A" if current["rain"] is None else f"{round(current['rain'], 1)}mm"
    current_condition = current["summary"]

    hourly = w["hourly"]
    checkpoints = []
    for idx in (0, 6, 12, 18, 23):
        if idx >= len(hourly):
            continue
        hour = hourly[idx]
        temp = "N/A" if hour["temp"] is None else f"{round(hour['temp'], 1)}C"
        rain = "N/A" if hour["rain_chance"] is None else f"{round(hour['rain_chance'], 1)}%"
        checkpoints.append(f"{hour['time']}: {hour['summary']}, {temp}, rain {rain}")

    return (
        f"WX: {w['location']}\n"
        f"Now: {current_condition}, {current_temp}, rain {current_rain}\n"
        "Next 24h:\n"
        + "\n".join(checkpoints)
    )


def format_fc_response(w):
    lines = [f"FC: {w['location']}"]

    for day in w["forecast"]:
        temp_min = "N/A" if day["temp_min"] is None else f"{round(day['temp_min'], 1)}C"
        temp_max = "N/A" if day["temp_max"] is None else f"{round(day['temp_max'], 1)}C"
        rain_chance = "N/A" if day["rain_chance"] is None else f"{round(day['rain_chance'], 1)}%"
        rain_total = "N/A" if day["rain_total"] is None else f"{round(day['rain_total'], 1)}mm"
        lines.append(
            f"{day['date']}: {day['summary']}, {temp_min}-{temp_max}, rain {rain_chance} ({rain_total})"
        )

    return "\n".join(lines)
