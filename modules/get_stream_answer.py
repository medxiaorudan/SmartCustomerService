from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from openai import OpenAI

from config import CONFIG_LIST
from util import create_ensemble_retriever


def stream_answer(question, document, faiss_vectorstore):
    for entry in get_answer(question, document, faiss_vectorstore):
        yield entry


def get_answer(question: str, docs_list: list[Document], faiss_vectorstore: FAISS):
    retriever = create_ensemble_retriever(docs_list, faiss_vectorstore)
    chunks = retriever.invoke(question)
    information = "\n".join([chunk.page_content for chunk in chunks])
    client = OpenAI(
        base_url=CONFIG_LIST[0]["base_url"],
        api_key="ollama"
    )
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
    else:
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
    stream = client.chat.completions.create(
        model=CONFIG_LIST[0]["model"],
        messages=messages,
        stream=True,
        temperature=0.7,
        max_tokens=1000
    )

    answer_content = ""
    for chunk in stream:
        if chunk.choices:
            content = chunk.choices[0].delta.content
            if content:
                answer_content += content
                yield content
                print(content, end="", flush=True)

