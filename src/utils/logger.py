import logging
import sys
from typing import Optional

def setup_logger(level: str = "INFO") -> logging.Logger:
    """Set up and configure the application logger
    
    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        
    Returns:
        The configured logger instance
    """
    # Convert string level to logging level constant
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    
    # Configure root logger
    logger = logging.getLogger("mod_downloader")
    logger.setLevel(numeric_level)
    
    # Remove existing handlers if any
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    # Create console handler
    console_handler = logging.StreamHandler(sys.stdout)
    
    # Set format - simple format for INFO and above, detailed for DEBUG
    if numeric_level <= logging.DEBUG:
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    else:
        formatter = logging.Formatter('%(message)s')
    
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    return logger

def get_logger() -> logging.Logger:
    """Get the application logger"""
    return logging.getLogger("mod_downloader")
