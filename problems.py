# Our own kind of error. When we raise it, the message is safe
# and friendly enough to show on the screen.


class Problem(Exception):
    pass
