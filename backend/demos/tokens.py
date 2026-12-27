"""Chapter 2: count the tokens of a few texts.

Run from the backend folder:  python -m demos.tokens
It needs OPENAI_API_KEY in .env and costs a very small amount of money.
"""

from openai import OpenAI

from app.config import get_settings

TEXTS = [
    "cat",
    "The cat sleeps.",
    "Internationalization",
    "const total = computed(() => price() * count());",
]


def main() -> None:
    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key.get_secret_value())
    print(f"Model: {settings.openai_embedding_model}")
    for text in TEXTS:
        result = client.embeddings.create(model=settings.openai_embedding_model, input=text)
        print(f"{len(text):3} characters  {result.usage.prompt_tokens:3} tokens  {text}")


if __name__ == "__main__":
    main()
