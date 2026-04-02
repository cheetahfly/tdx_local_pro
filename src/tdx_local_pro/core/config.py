import os
import configparser
from pathlib import Path
from typing import Optional, Dict, Any

from .exceptions import ConfigError
from .constants import NETWORK_DEFAULT_HOSTS


class Config:
    _instance: Optional["Config"] = None
    _config: configparser.ConfigParser

    def __new__(cls, config_path: Optional[str] = None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, config_path: Optional[str] = None):
        if self._initialized:
            return

        self._config = configparser.ConfigParser()
        self._config_path = config_path or self._find_config_file()

        if self._config_path and Path(self._config_path).exists():
            self._config.read(self._config_path, encoding="utf-8")
        elif config_path:
            raise ConfigError(f"配置文件不存在: {config_path}")

        self._initialized = True

    def _find_config_file(self) -> Optional[str]:
        search_paths = [
            Path.cwd() / "config.ini",
            Path(__file__).parent.parent.parent.parent / "config.ini",
        ]

        for path in search_paths:
            if path.exists():
                return str(path)

        return None

    def get(self, section: str, key: str, fallback: Any = None) -> Any:
        try:
            return self._config.get(section, key)
        except (configparser.NoSectionError, configparser.NoOptionError):
            return fallback

    def get_int(self, section: str, key: str, fallback: int = 0) -> int:
        try:
            return self._config.getint(section, key)
        except (configparser.NoSectionError, configparser.NoOptionError, ValueError):
            return fallback

    def get_float(self, section: str, key: str, fallback: float = 0.0) -> float:
        try:
            return self._config.getfloat(section, key)
        except (configparser.NoSectionError, configparser.NoOptionError, ValueError):
            return fallback

    def get_bool(self, section: str, key: str, fallback: bool = False) -> bool:
        try:
            return self._config.getboolean(section, key)
        except (configparser.NoSectionError, configparser.NoOptionError, ValueError):
            return fallback

    @property
    def tdx_path(self) -> str:
        return self.get("tdx", "path", "C:/tdx")

    @property
    def hq_port(self) -> int:
        return self.get_int("tdx", "hq_port", 7709)

    @property
    def exhq_port(self) -> int:
        return self.get_int("tdx", "exhq_port", 7727)

    @property
    def database_path(self) -> str:
        return self.get("database", "path", "./tdx_local_pro.db")

    @property
    def api_host(self) -> str:
        return self.get("api", "host", "0.0.0.0")

    @property
    def api_port(self) -> int:
        return self.get_int("api", "port", 8000)

    @property
    def api_debug(self) -> bool:
        return self.get_bool("api", "debug", False)

    @property
    def hq_hosts(self) -> list:
        hosts_str = self.get("network", "hq_hosts", "")
        return self._parse_hosts(hosts_str) if hosts_str else NETWORK_DEFAULT_HOSTS["hq"]

    @property
    def exhq_hosts(self) -> list:
        hosts_str = self.get("network", "exhq_hosts", "")
        return self._parse_hosts(hosts_str) if hosts_str else NETWORK_DEFAULT_HOSTS["exhq"]

    @property
    def network_timeout(self) -> int:
        return self.get_int("network", "timeout", 30)

    @property
    def network_retry(self) -> int:
        return self.get_int("network", "retry", 3)

    def _parse_hosts(self, hosts_str: str) -> list:
        hosts = []
        for item in hosts_str.split(","):
            item = item.strip()
            if ":" in item:
                host, port = item.rsplit(":", 1)
                hosts.append((host.strip(), int(port.strip())))
        return hosts


def get_config(config_path: Optional[str] = None) -> Config:
    return Config(config_path)


def init_config(config_path: Optional[str] = None) -> Config:
    config = Config(config_path)
    Config._instance = config
    return config
