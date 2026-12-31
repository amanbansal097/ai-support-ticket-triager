from langchain_ollama import ChatOllama
from functools import lru_cache


@lru_cache(maxsize=1)
def load_llm():
    return ChatOllama(
        model="qwen2.5:7b",
        temperature=0,
        num_ctx=4096,
        num_predict=512,
        base_url="http://localhost:11434"
    )