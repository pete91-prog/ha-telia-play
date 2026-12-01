"""Constants for the Telia Play integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "telia_play"
PLATFORMS: Final = ["sensor", "switch", "button", "text"]

CONF_COUNTRY: Final = "country"
CONF_USERNAME: Final = "username"
CONF_PASSWORD: Final = "password"
CONF_INCLUDE_CHANNELS: Final = "include_channels"
CONF_LOGIN_METHOD: Final = "login_method"
CONF_IMAP_HOST: Final = "imap_host"
CONF_IMAP_PORT: Final = "imap_port"
CONF_IMAP_USERNAME: Final = "imap_username"
CONF_IMAP_PASSWORD: Final = "imap_password"
CONF_IMAP_FOLDER: Final = "imap_folder"
CONF_GEMMA_URL: Final = "gemma_url"
CONF_GEMMA_MODEL: Final = "gemma_model"
CONF_WEBHOOK_ID: Final = "webhook_id"
DEFAULT_GEMMA_MODEL: Final = "gemma3"
LOGIN_PASSWORD: Final = "password"
LOGIN_TV_CODE: Final = "tv_code"
DEFAULT_IMAP_HOST: Final = "imap.gmail.com"
DEFAULT_IMAP_PORT: Final = 993
DEFAULT_IMAP_FOLDER: Final = "INBOX"
IMAP_POLL_SECONDS: Final = 30
EVENT_IMAP_CONTENT: Final = "imap_content"

CONF_DEVICE_ID: Final = "device_id"
CONF_BOOT_ID: Final = "boot_id"
CONF_ACCESS_TOKEN: Final = "access_token"
CONF_REFRESH_TOKEN: Final = "refresh_token"
CONF_VALID_TO: Final = "valid_to"

DEFAULT_COUNTRY: Final = "NO"
SCAN_INTERVAL_SECONDS: Final = 300

SERVICE_ENABLE: Final = "enable_service"
SERVICE_DISABLE: Final = "disable_service"
SERVICE_SET_SERVICES: Final = "set_streaming_services"
SERVICE_ACTIVATE: Final = "activate_service"
SERVICE_SUBMIT_CODE: Final = "submit_activation_code"
SERVICE_SUBMIT_MESSAGE: Final = "submit_activation_message"
SERVICE_SET_MAILBOX: Final = "set_mailbox"

ATTR_SERVICE: Final = "service"
ATTR_SERVICES: Final = "services"
ATTR_CODE: Final = "code"
ATTR_MESSAGE: Final = "message"

NOTIFICATION_ID_PREFIX: Final = "telia_play_activate"

USER_AGENT: Final = (
    "Mozilla/5.0 (Linux; Home Assistant) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36 TeliaPlay/1.1"
)
AUTH_PENDING_CODE: Final = "50015"
CLIENT_NAME: Final = "accountweb"
CLIENT_NAME_WEB: Final = "web"
CLIENT_VERSION: Final = "1.24.1"
WHITE_LABEL: Final = "TELIA"
SHARED_LOGIN_URL: Final = (
    "https://logingateway-telia.clientapi-prod.live.tv.telia.net/logingateway"
)

PURCHASE_GATEWAY: Final = (
    "https://purchasegateway-telia.clientapi-prod.live.tv.telia.net/purchasegateway"
)
ENGAGEMENT_GATEWAY: Final = (
    "https://engagementgateway-telia.clientapi-prod.live.tv.telia.net/engagementgateway"
)

TELIA_AUTH_HOST_SUFFIXES: Final = (
    "teliaplay.no",
    "teliaplay.se",
    "teliaplay.fi",
    "teliaplay.dk",
    "telia.no",
    "telia.se",
    "telia.fi",
    "telia.dk",
    "telia.net",
    "telia.com",
    "teliacompany.com",
    "live.tv.telia.net",
    "t6a.net",
)

COUNTRIES: Final = {
    "NO": {
        "code": "NO",
        "name": "Norway",
        "login_url": "https://logingateway.teliaplay.no/logingateway",
        "login_origin": "https://login.teliaplay.no",
        "account_url": "https://account.teliaplay.no",
        "play_url": "https://www.teliaplay.no",
        "timezone": "Europe/Oslo",
        "has_points_menu": True,
    },
    "SE": {
        "code": "SE",
        "name": "Sweden",
        "login_url": "https://logingateway.teliaplay.se/logingateway",
        "login_origin": "https://login.teliaplay.se",
        "account_url": "https://account.teliaplay.se",
        "play_url": "https://www.teliaplay.se",
        "timezone": "Europe/Stockholm",
        "has_points_menu": False,
    },
    "FI": {
        "code": "FI",
        "name": "Finland",
        "login_url": "https://logingateway.teliaplay.fi/logingateway",
        "login_origin": "https://login.teliaplay.fi",
        "account_url": "https://account.teliaplay.fi",
        "play_url": "https://www.teliaplay.fi",
        "timezone": "Europe/Helsinki",
        "has_points_menu": False,
    },
    "DK": {
        "code": "DK",
        "name": "Denmark",
        "login_url": "https://logingateway.teliaplay.dk/logingateway",
        "login_origin": "https://login.teliaplay.dk",
        "account_url": "https://account.teliaplay.dk",
        "play_url": "https://www.teliaplay.dk",
        "timezone": "Europe/Copenhagen",
        "has_points_menu": False,
    },
}
