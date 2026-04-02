class TdxLocalProError(Exception):
    pass


class ConfigError(TdxLocalProError):
    pass


class DataSourceError(TdxLocalProError):
    pass


class FileNotFoundError(DataSourceError):
    pass


class NetworkError(TdxLocalProError):
    pass


class ConnectionError(NetworkError):
    pass


class TimeoutError(NetworkError):
    pass


class DatabaseError(TdxLocalProError):
    pass


class ValidationError(TdxLocalProError):
    pass


class MarketNotSupportedError(DataSourceError):
    pass


class ProductTypeNotSupportedError(DataSourceError):
    pass
