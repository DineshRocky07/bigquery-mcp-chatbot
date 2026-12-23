import os
from dotenv import load_dotenv

from litellm import completion

from v1.tools import tools, get_table_info

import json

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

    message.append(ai_message)



    if ai_message.tool_calls:
         for tool_call in ai_message.tool_calls:
              function_name = tool_call.function.name
              arguments = json.loads(
                tool_call.function.arguments
                                )

              print("Tool:", function_name)
              print("Arguments:", arguments)

              if function_name == "get_table_info":
                    result = get_table_info(table_name=arguments["table_name"])
              else:
                result = {"error": "Unknown tool"}

              print("Tool result:", result)

              message.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(result)
                    })

         final_response = completion(
                    model=model_name,
                    messages=message,
                    api_key=os.getenv("GOOGLE_API_KEY"),
                    num_retries=2
                )

         final_message = final_response.choices[0].message

         message.append(final_message)

         print("Assistant:", final_message.content)

    else:
         print("Assistant:", ai_message.content)









