from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from the environment, for example ROOMLEDGER_DATABASE_URL."""

    model_config = SettingsConfigDict(env_prefix="ROOMLEDGER_")
    # The app signs in as a user with few rights. Only migrations use the owner, who can change tables.
    database_url: str = "postgresql://roomledger_app@127.0.0.1:5544/roomledger"
    owner_url: str = "postgresql://roomledger@127.0.0.1:5544/roomledger"
    secure_cookies: bool = False  # turn on wherever the site uses https


settings = Settings()
