from v2.model import llm

from v2.prompts import prompt

chain = prompt | llm

response = chain.invoke(
    {
        "level": "beginner",
        "question": "What is a dataset?"
    }
)


print(response.text)
print(response.usage_metadata)