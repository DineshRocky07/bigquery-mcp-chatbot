import os

from dotenv import load_dotenv
from langchain_litellm import ChatLiteLLM

load_dotenv()

os.environ["GEMINI_API_KEY"] = os.environ["GOOGLE_API_KEY"]


llm = ChatLiteLLM(
     model=os.environ["MODEL_NAME"],
    temperature=0.2
)


if __name__ == "__main__":
    response = llm.invoke(
        "explain what is bigquery and how to use it"
    )

    print(response.text)
    print(response.usage_metadata)