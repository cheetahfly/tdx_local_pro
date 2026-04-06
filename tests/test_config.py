"""Tests for Config."""

import pytest

from src.tdx_local_pro.core.config import Config, get_config, init_config


class TestConfig:
    def test_config_singleton(self):
        """Test that get_config returns the same instance."""
        config1 = get_config()
        config2 = get_config()
        assert config1 is config2

    def test_config_properties(self, config):
        """Test that config properties work."""
        assert config.tdx_path is not None
        assert config.database_path is not None
        assert isinstance(config.hq_port, int)
        assert isinstance(config.api_port, int)

    def test_config_hq_hosts(self, config):
        """Test HQ hosts parsing."""
        hosts = config.hq_hosts
        assert isinstance(hosts, list)
        for host in hosts:
            assert isinstance(host, tuple)
            assert len(host) == 2
            assert isinstance(host[0], str)
            assert isinstance(host[1], int)

    def test_config_exhq_hosts(self, config):
        """Test EXHQ hosts parsing."""
        hosts = config.exhq_hosts
        assert isinstance(hosts, list)

    def test_config_network_timeout(self, config):
        """Test network timeout property."""
        assert config.network_timeout > 0

    def test_config_api_debug(self, config):
        """Test API debug property."""
        assert isinstance(config.api_debug, bool)

    def test_init_config_clears_cache(self):
        """Test that init_config clears the cache."""
        config1 = get_config()
        init_config()
        config2 = get_config()
        # After init_config, should be a new instance
        assert config1 is not config2

    def test_config_defaults(self):
        """Test that defaults work when config file is missing."""
        # When passing a non-existent path, it should raise ConfigError
        # because we explicitly passed a path that doesn't exist
        with pytest.raises(Exception):
            Config("/nonexistent/path/config.ini")

    def test_config_get_methods(self, config):
        """Test generic get methods."""
        # Should return fallback for non-existent values
        val = config.get("nonexistent_section", "nonexistent_key", "fallback")
        assert val == "fallback"

        val = config.get_int("nonexistent_section", "nonexistent_key", 42)
        assert val == 42

        val = config.get_bool("nonexistent_section", "nonexistent_key", True)
        assert val is True
