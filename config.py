"""App settings. Values match the README of the capstone."""

import os
from zoneinfo import ZoneInfo

DEFAULT_DB = "mysql+pymysql://pharmacy:pharmacy123@localhost:3306/pharmacy"
DEFAULT_TEST_DB = "mysql+pymysql://pharmacy:pharmacy123@localhost:3306/pharmacy_test"


class Config:
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", DEFAULT_DB)
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 280}


class TestConfig(Config):
    # tests use a separate database so your real data is never touched
    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DB)


# Business settings
TIMEZONE = ZoneInfo("Asia/Kolkata")
ADMIN_WINDOW_MINUTES = 60      
NEAR_EXPIRY_DAYS = 30          
EXPIRY_JOB_TIME = "00:15"      
