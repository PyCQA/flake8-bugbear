def take_first_idle(sessions):
    for name, session in sessions.items():
        if session.is_idle:
            return sessions.pop(name)


def remove_first_idle(sessions):
    for name, session in sessions.items():
        if session.is_idle:
            del sessions[name]
            return


def remove_idle(sessions, stop):
    for name, session in sessions.items():
        if session.is_idle:
            del sessions[name]  # B909: 12
            if stop:
                return
