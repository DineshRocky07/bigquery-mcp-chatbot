import os
from dotenv import load_dotenv

from litellm import completion

from tools import tools, get_table_info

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
        fallbacks=["gemini/gemini-2.5-flash"],
        tools=tools,
        tool_choice="auto"
    )


    ai_message = response.choices[0].message

    print(ai_message)

    answer = response.choices[0].message.content

    message.append({
        "role": "assistant",
        "content": answer
    })

    if user_input.lower() == "clear":
        del message[:1]
        print("Conversation cleared. You can start a new conversation.")
        continue


    
    
    print(f"assistant: {answer}")
    print("Token usage:", response.usage)





