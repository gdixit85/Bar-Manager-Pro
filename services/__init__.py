"""
Shared Helper Functions and Utilities

Contains utility functions used across multiple blueprints.
"""

import os
import sys
import glob
import logging

error_logger = logging.getLogger('error')

# Default values
DEFAULT_VAT_PERCENT = 10
DEFAULT_LOW_STOCK_THRESHOLD = 10


def resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller."""
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


def get_exe_dir():
    """Get the executable directory for portable mode."""
    return (
        os.path.dirname(sys.executable)
        if getattr(sys, "frozen", False)
        else os.path.dirname(os.path.abspath(__file__))
    )


def get_data_dir():
    """Get the data directory path, creating if needed."""
    exe_dir = get_exe_dir()
    data_dir = os.path.join(exe_dir, "instance")
    if not os.path.exists(data_dir):
        os.makedirs(data_dir)
    return data_dir


def get_config_path():
    """Get the config file path."""
    import json
    data_dir = get_data_dir()
    config_path = os.path.join(data_dir, "config.json")
    if not os.path.exists(config_path):
        default_config = {"barName": "Visava Bar", "dashboardTitle": "Dashboard"}
        with open(config_path, "w") as f:
            json.dump(default_config, f, indent=2)
    return config_path


def get_reports_dir():
    """Get the reports directory path, creating if needed."""
    static_dir = resource_path("build/static")
    reports_dir = os.path.join(static_dir, "reports")
    if not os.path.exists(reports_dir):
        os.makedirs(reports_dir)
    return reports_dir


def cleanup_old_reports():
    """Deletes old .xlsx reports from the temp directory."""
    try:
        reports_dir = get_reports_dir()
        error_logger.info("Running cleanup for old reports...")
        files = glob.glob(os.path.join(reports_dir, "*.xlsx"))
        for f in files:
            try:
                os.remove(f)
                error_logger.info(f"Removed old report: {f}")
            except Exception as e:
                error_logger.error(f"Failed to remove report {f}: {e}")
    except Exception as e:
        error_logger.error(f"Report cleanup failed: {e}")


def get_or_create_setting():
    """Get or create default application settings."""
    from models import Setting, db
    setting = Setting.query.first()
    if not setting:
        setting = Setting(
            vat_rate=DEFAULT_VAT_PERCENT / 100.0,
            low_stock_threshold=DEFAULT_LOW_STOCK_THRESHOLD,
            login_pin="1234",
        )
        db.session.add(setting)
        db.session.commit()
    return setting
