import os
import yaml

def load_config(path: str = os.path.join(os.path.dirname(__file__), "config.yaml")) -> dict:
    """
    Loads the YAML configuration file.
    
    Args:
        path (str): The path to the YAML configuration file.
        
    Returns:
        dict: The configuration as a dictionary.
    
    Raises:
        FileNotFoundError: If the config file does not exist.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"Config file '{path}' not found.")
    with open(path, "r") as f:
        return yaml.safe_load(f)

