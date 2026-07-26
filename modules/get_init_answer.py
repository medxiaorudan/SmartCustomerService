from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from openai import OpenAI

from config import CONFIG_LIST
from util import create_ensemble_retriever


def get_init_answer(question: str, docs_list: list[Document] = None, faiss_vectorstore: FAISS = None) -> str:
    client = OpenAI(
        base_url=CONFIG_LIST[0]["base_url"],
        api_key="ollama"
    )

    messages = [
        {
            "role": "system",
            "content": "You are a smart customer service agent. Answer the user question."
        },
        {
            "role": "user",
            "content": f"Question: {question}"
        }
    ]
    if docs_list and faiss_vectorstore:
        retriever = create_ensemble_retriever(docs_list, faiss_vectorstore)
        chunks = retriever.invoke(question)
        information = "\n".join([chunk.page_content for chunk in chunks])
        if information:
            messages = [
                {
                    "role": "system",
                    "content": "You are a smart customer service agent. Answer the user question with the provided product/company information."
                },
                {
                    "role": "user",
                    "content": f"Company Information:\n{information}\n\nQuestion: {question}"
                }
            ]
    llm_answer = client.chat.completions.create(
        model=CONFIG_LIST[0]["model"],
        messages=messages,
        temperature=0.7,
        max_tokens=1000
    ).choices[0].message.content

    return llm_answer
