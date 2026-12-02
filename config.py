import os
from dotenv import load_dotenv

load_dotenv(override=True)

from openai import OpenAI
from tavily import TavilyClient

MODEL = "gpt-5-mini"
JUDGE_MODEL = "gpt-5-mini"
MAX_STEPS = 10
MAX_OUTPUT_TOKENS = 8000
TIME_SEARCH = "week"

client = OpenAI()
tavily = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])