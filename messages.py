"""Status messages for the terminal or the systemd journal."""


def say(text: str) -> None:
    """Print at once. A broken output must not stop the lamp control or the supervision."""
    try:
        print(text, flush=True)
    except (OSError, ValueError):  # the reader is gone, or the output is closed
        pass
