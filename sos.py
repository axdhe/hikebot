sos_state = {}

def handle_sos(user, msg):
    msg = msg.upper()

    if user not in sos_state:
        sos_state[user] = "pending"
        return "Confirm SOS? Reply YES"

    if sos_state[user] == "pending" and "YES" in msg:
        sos_state[user] = "triggered"
        return "SOS TRIGGERED. Help notified."

    return "Send SOS to begin"