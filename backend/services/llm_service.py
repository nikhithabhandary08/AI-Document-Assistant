
import os
import requests
from dotenv import load_dotenv

load_dotenv()

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.2:3b"

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-120b"


def generate_answer(query: str, context_chunks: list[str]) -> str:
    """Generate a grounded answer using retrieved document context."""

    if not context_chunks:
        return "I could not find this information in the document."

    formatted_chunks = []

    for i, chunk in enumerate(context_chunks, start=1):
        formatted_chunks.append(
            f"--- RETRIEVED CHUNK {i} ---\n{chunk}"
        )

    context = "\n\n".join(formatted_chunks)

    prompt = f"""
You are an AI document assistant.

Your task is to answer the user's question using ONLY the retrieved
document chunks below.

IMPORTANT RULES:

1. Do not use outside knowledge.
2. Do not invent facts, names, IDs, numbers, or relationships.
3. Identify the specific entity, topic, project, person, or section
   mentioned in the user's question.
4. Prefer information from the retrieved chunk that most directly
   matches the user's question.
5. Do not combine values from different projects, topics, sections,
   or entities unless the document clearly shows that they belong
   together.
6. If the document contains several similar entities, make sure the
   answer belongs to the entity asked about.
7. If the retrieved context does not provide enough reliable
   information to answer the question, say exactly:
   "I could not find this information in the document."
8. Keep the answer concise and factual.
9. For lists of IDs, names, or other values, return only values that
   are explicitly supported by the relevant document section.
10. The order and grouping of the document may be important, especially
    when PDF tables have been converted into plain text.

Retrieved document context:

{context}

User question:

{query}

Answer:
""".strip()

    groq_api_key = os.getenv("GROQ_API_KEY")

    try:
        if groq_api_key:
            response = requests.post(
                GROQ_URL,
                headers={
                    "Authorization": f"Bearer {groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": GROQ_MODEL,
                    "messages": [
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0,
                },
                timeout=120,
            )

            response.raise_for_status()
            data = response.json()
            answer = data["choices"][0]["message"]["content"].strip()

        else:
            response = requests.post(
                OLLAMA_URL,
                json={
                    "model": OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": 0},
                },
                timeout=120,
            )

            response.raise_for_status()
            data = response.json()
            answer = data.get("response", "").strip()

    except requests.ConnectionError:
        return "Unable to connect to the AI service. Please check your connection."

    except requests.Timeout:
        return "The AI model took too long to respond. Please try again."

    except requests.RequestException:
        return "The AI service is currently unavailable. Please try again."

    except (KeyError, IndexError, TypeError, ValueError):
        return "The AI service returned an invalid response. Please try again."

    if not answer:
        return "I could not find this information in the document."

    return answer
