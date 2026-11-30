"""One production entry point for containers and Python hosting providers."""

import os


def positive_integer(name, default, maximum):
    value = int(os.environ.get(name, default))
    if value < 1 or value > maximum:
        raise ValueError(f"{name} must be between 1 and {maximum}")
    return value


bind = f"0.0.0.0:{positive_integer('PORT', 8050, 65535)}"
workers = positive_integer("WEB_CONCURRENCY", 2, 16)
threads = positive_integer("GUNICORN_THREADS", 2, 16)
timeout = 60
graceful_timeout = 30
keepalive = 5
preload_app = True
accesslog = "-"
errorlog = "-"
capture_output = True
