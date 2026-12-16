
import os


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "pharmacy-dev-key")
    JSON_SORT_KEYS = False


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True


class ProductionConfig(Config):
    DEBUG = False
