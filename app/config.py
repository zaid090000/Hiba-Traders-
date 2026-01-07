"""
Application Configuration Settings
Created: 2026-01-07 15:56:09 UTC
Author: zaid090000
"""

import os
from datetime import datetime


class Config:
    """Base configuration class with default settings"""
    
    # Application Settings
    APP_NAME = "Hiba Traders"
    APP_VERSION = "1.0.0"
    DEBUG = False
    TESTING = False
    
    # Security Settings
    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-secret-key-change-in-production"
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    
    # Database Settings
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = False
    
    # API Settings
    JSON_SORT_KEYS = False
    JSONIFY_PRETTYPRINT_REGULAR = False
    
    # Pagination Settings
    ITEMS_PER_PAGE = 20
    MAX_ITEMS_PER_PAGE = 100
    
    # Logging Settings
    LOG_LEVEL = "INFO"
    LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # Timestamps
    CREATED_DATE = "2026-01-07"
    CREATED_TIME_UTC = "15:56:09"
    

class DevelopmentConfig(Config):
    """Development environment configuration"""
    
    DEBUG = True
    SQLALCHEMY_ECHO = True
    LOG_LEVEL = "DEBUG"
    SESSION_COOKIE_SECURE = False
    

class ProductionConfig(Config):
    """Production environment configuration"""
    
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = True
    

class TestingConfig(Config):
    """Testing environment configuration"""
    
    TESTING = True
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    

# Configuration Dictionary
config = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
    "default": DevelopmentConfig,
}


def get_config(env=None):
    """
    Get configuration class based on environment
    
    Args:
        env (str): Environment name (development, production, testing)
        
    Returns:
        Config: Configuration class for the specified environment
    """
    if env is None:
        env = os.environ.get("FLASK_ENV", "development")
    
    return config.get(env, config["default"])
