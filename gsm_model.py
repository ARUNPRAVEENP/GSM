# Save this file as: models/gsm_model.py
import json
import logging
from typing import Dict, Any, List
import os

# A simple path handler for standalone execution
def get_app_data_path(filename):
    """Gets the path to a data file in the project's root directory."""
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(project_root, filename)

class GsmModel:
    """Handles saving/loading of config and SMS logs."""
    def __init__(self):
        self.settings_path = get_app_data_path("app_settings.json")
        self.log_path = get_app_data_path("sms_log.json")

    # --- Settings Methods ---
    def _get_settings(self) -> Dict[str, Any]:
        try:
            with open(self.settings_path, 'r') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _save_settings(self, settings: Dict[str, Any]):
        with open(self.settings_path, 'w') as f:
            json.dump(settings, f, indent=4)

    def get_gsm_config(self) -> Dict[str, Any]:
        settings = self._get_settings()
        return settings.get('gsm_config', {
            'enabled': False, 'port': 'COM1', 'baudrate': 9600,
            'sms_template': "Vehicle: {vehicle_no}, Gross: {gross_weight} kg, Net: {net_weight} kg."
        })

    def save_gsm_config(self, config: Dict[str, Any]):
        settings = self._get_settings()
        settings['gsm_config'] = config
        self._save_settings(settings)
        logging.info("GSM configuration saved.")

    # --- SMS Log Methods ---
    def get_sms_logs(self) -> List[Dict[str, Any]]:
        """Reads all SMS log entries from the log file."""
        try:
            with open(self.log_path, 'r') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def log_sms_attempt(self, log_entry: Dict[str, Any]):
        """Appends a new SMS log entry to the log file."""
        logs = self.get_sms_logs()
        logs.insert(0, log_entry) # Insert at the beginning for newest first
        with open(self.log_path, 'w') as f:
            json.dump(logs, f, indent=4)