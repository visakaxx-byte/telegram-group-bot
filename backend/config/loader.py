"""
YAML configuration file loader with error handling.
"""
import os
from pathlib import Path
from typing import Dict, Any
import yaml
from loguru import logger


# Configuration directory - supports environment variable override
CONFIG_DIR = Path(os.getenv('CONFIG_DIR', Path(__file__).parent.parent.parent / "config"))


def load_yaml_config(file_path: str) -> Dict[str, Any]:
    """
    Load and parse a YAML configuration file.

    Args:
        file_path: Absolute path to the YAML file

    Returns:
        Dictionary containing the parsed YAML configuration

    Raises:
        FileNotFoundError: If the configuration file doesn't exist
        yaml.YAMLError: If the YAML file is malformed
    """
    path = Path(file_path)

    if not path.exists():
        logger.error(f"Configuration file not found: {file_path}")
        raise FileNotFoundError(f"Configuration file not found: {file_path}")

    try:
        with open(path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
            logger.info(f"Successfully loaded configuration from: {file_path}")
            return config
    except yaml.YAMLError as e:
        logger.error(f"Failed to parse YAML file {file_path}: {e}")
        raise


def load_llm_config(file_path: str = None) -> Dict[str, Any]:
    """
    Load LLM and embedding configuration.

    Args:
        file_path: Optional custom path to llm.yaml.
                  If not provided, uses default location.

    Returns:
        Dictionary containing LLM configuration

    Raises:
        FileNotFoundError: If the configuration file doesn't exist
        yaml.YAMLError: If the YAML file is malformed
    """
    if file_path is None:
        # Default to config/llm.yaml
        file_path = str(CONFIG_DIR / "llm.yaml")

    logger.debug(f"Loading LLM configuration from: {file_path}")
    config = load_yaml_config(file_path)

    # Validate structure
    if 'llm' not in config:
        logger.warning("LLM configuration missing 'llm' key")
    if 'embedding' not in config:
        logger.warning("LLM configuration missing 'embedding' key")

    return config


def load_config() -> Dict[str, Any]:
    """
    Load all configuration files and merge them.

    Returns:
        Dictionary containing all configurations:
        - llm: LLM configuration
        - embedding: Embedding configuration

    Raises:
        FileNotFoundError: If any configuration file doesn't exist
        yaml.YAMLError: If any YAML file is malformed
    """
    config = {}

    try:
        # Load LLM config
        llm_config = load_llm_config()
        config.update(llm_config)
    except Exception as e:
        logger.warning(f"Failed to load LLM config: {e}")

    return config
