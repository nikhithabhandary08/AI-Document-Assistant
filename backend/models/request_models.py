from pydantic import BaseModel, Field


class QuestionRequest(BaseModel):
    question: str = Field(
        min_length=1,
        description="Question to ask about the uploaded document.",
    )

    document_id: str = Field(
        min_length=1,
        description="ID of the document to search.",
    )