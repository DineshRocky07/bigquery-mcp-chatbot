from model import llm

from prompts import prompt

chain = prompt | llm

response = chain.invoke(
    {
        "level": "beginner",
        "question": "What is a dataset?"
    }
)


print(response.text)
print(response.usage_metadata)