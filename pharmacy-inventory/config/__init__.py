
import os
from dotenv import load_dotenv
from sqlalchemy.engine import make_url
load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = make_url(
        os.getenv("DATABASE_URL")
    ).set(database="pharmacy_inventory_test")


class ProductionConfig(Config):
    DEBUG = False
