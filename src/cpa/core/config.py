from pydantic import BaseModel
from dotenv import load_dotenv
import os

load_dotenv()

class Settings(BaseModel):
    slack_webhook: str | None = os.getenv("SALCK_WEBHOOK")
    email_from: str | None = os.getenv("EMAIL_FROM")

Settings = Settings()