import os
import dotenv
from dotenv import load_dotenv

load_dotenv(override=True)
QWEN_API_KEY = os.getenv("QWEN_API_KEY")
QWEN_API_URL = os.getenv("QWEN_API_BASE_URL")
TONGYONG_API_KEY = os.getenv("TONGYONG_API_KEY")