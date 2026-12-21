import os
from pyexpat.errors import messages
from dotenv import load_dotenv

from litellm import completion

load_dotenv()

model_name = os.getenv("MODEL_NAME")

if not os.getenv("GOOGLE_API_KEY"):
    raise ValueError("GOOGLE_API_KEY is missing")


message = [
    {
        "role": "system",
        "content": "You are a helpful BigQuery AI assistant"
    }
]

while True:
    user_input = input("you: ").strip()

    if user_input.lower() == "exit":
        break
    if not user_input:
        continue
    
    message.append({"role": "user", "content": user_input})

    response = completion(
        model=model_name,
        messages=message,
        api_key=os.getenv("GOOGLE_API_KEY"),
        num_retries=2,
        fallbacks=["gemini/gemini-2.5-flash"]
    )

    answer = response.choices[0].message.content

    message.append({
        "role": "assistant",
        "content": answer
    })

    if user_input.lower() == "clear":
        message = [
            {
                "role": "system",
                "content": "You are a helpful BigQuery AI assistant"
            }
        ]
        print("Conversation cleared.")
        continue
    
    print(f"assistant: {answer}")
    print("Token usage:", response.usage)





