import json
import os

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

app = Flask(__name__)
app.url_map.strict_slashes = False

environment = (
    os.environ["APP_CONFIG"]
    if ("APP_CONFIG" in os.environ)
    else "config.ProductionConfig"
)
app.config.from_object(environment)

app.config.update(
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

from werkzeug.datastructures import ImmutableDict

jinja_options = ImmutableDict(extensions=["jinja2.ext.autoescape", "jinja2.ext.with_"])
app.jinja_env.autoescape = True

from flask_wtf.csrf import CSRFProtect

csrf = CSRFProtect(app)
csrf.init_app(app)

import logging
from logging.handlers import RotatingFileHandler

if not os.path.exists(app.config["APP_LOG_FILE_PATH"]):
    os.makedirs(app.config["APP_LOG_FILE_PATH"])

log_file = app.config["APP_LOG_FILE_PATH"] + "/" + app.config["APP_LOG_FILE_NAME"]
log_file_handler = RotatingFileHandler(log_file, maxBytes=500000, backupCount=9)
log_stream_handler = logging.StreamHandler()

if app.config["APP_LOG_LEVEL"] == "INFO":
    log_format = "%(asctime)s %(levelname)s: %(message)s "
    log_file_handler.setLevel(logging.INFO)
    log_stream_handler.setLevel(logging.INFO)
elif app.config["APP_LOG_LEVEL"] == "DEBUG":
    log_format = "%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]"
    log_file_handler.setLevel(logging.DEBUG)
    log_stream_handler.setLevel(logging.DEBUG)

log_file_handler.setFormatter(logging.Formatter(log_format))
log_stream_handler.setFormatter(logging.Formatter(log_format))

logger = logging.getLogger(app.config["WSGI_SERVER"])
logger.addHandler(log_file_handler)
logger.addHandler(log_stream_handler)

app.logger.addHandler(log_file_handler)
app.logger.addHandler(log_stream_handler)
app.logger.handlers = logger.handlers
app.logger.setLevel(logger.level)

db = SQLAlchemy(app)
migrate = Migrate(app, db)

import views
import auth
