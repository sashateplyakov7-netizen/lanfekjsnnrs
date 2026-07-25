from arq.connections import RedisSettings

from musicbot.config import get_settings


def get_redis_settings() -> RedisSettings:
    settings = get_settings()
    # arq expects host/port/db or a full RedisSettings
    # Parse simple redis://host:port/db
    url = settings.redis_url
    # redis://localhost:6379/0
    without_scheme = url.split("://", 1)[-1]
    auth = None
    if "@" in without_scheme:
        auth_part, without_scheme = without_scheme.rsplit("@", 1)
        if ":" in auth_part:
            _, password = auth_part.split(":", 1)
            auth = password
        else:
            auth = auth_part
    host_port, _, db = without_scheme.partition("/")
    if ":" in host_port:
        host, port_s = host_port.split(":")
        port = int(port_s)
    else:
        host, port = host_port, 6379
    db = int(db) if db else 0
    return RedisSettings(host=host, port=port, database=db, password=auth)
