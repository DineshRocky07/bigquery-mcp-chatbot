from langchain_core.prompts import ChatPromptTemplate


prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Explain BigQuery concepts for a {level}."
            "Use one example."
        ),

        (
            "human",
           "{question}"
        )
    ])