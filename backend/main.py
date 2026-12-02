
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from backend.models.request_models import QuestionRequest
from backend.services.document_service import extract_text_from_pdf
from backend.services.indexing_service import index_document
from backend.services.llm_service import generate_answer
from backend.services.rag_service import retrieve_from_saved_index


app = FastAPI(title="AI Document Assistant")


# CORS configuration for the deployed Netlify frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://ai-document-assistant-nk.netlify.app"
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


UPLOAD_DIR = Path("data/uploads")
VECTORSTORE_DIR = Path("data/vectorstore")


@app.get("/")
def home():
    return {
        "message": "AI Document Assistant API is running!"
    }


@app.post("/documents/upload")
async def upload_document(file: UploadFile = File(...)):
    """Upload, validate, extract, and index a PDF document."""

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No file was selected.",
        )

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported.",
        )

    file_content = await file.read()

    if not file_content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty.",
        )

    try:
        import pymupdf

        with pymupdf.open(
            stream=file_content,
            filetype="pdf",
        ) as document:

            if document.page_count == 0:
                raise HTTPException(
                    status_code=400,
                    detail="The uploaded PDF contains no pages.",
                )

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is not a valid or readable PDF.",
        )

    safe_filename = Path(file.filename).name

    # Generate a unique ID for every uploaded document.
    document_id = uuid4().hex

    UPLOAD_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_path = UPLOAD_DIR / f"{document_id}_{safe_filename}"

    file_path.write_bytes(file_content)

    try:
        extracted_text = extract_text_from_pdf(
            str(file_path)
        )

        if not extracted_text.strip():
            file_path.unlink(missing_ok=True)

            raise HTTPException(
                status_code=400,
                detail="The PDF contains no extractable text.",
            )

        chunks_indexed = index_document(
            extracted_text,
            document_id,
        )

    except HTTPException:
        raise

    except Exception as exc:
        file_path.unlink(missing_ok=True)

        # Remove a partially created index if indexing failed.
        document_vectorstore = VECTORSTORE_DIR / document_id

        if document_vectorstore.exists():
            import shutil

            shutil.rmtree(document_vectorstore)

        raise HTTPException(
            status_code=500,
            detail=f"Failed to process the document: {exc}",
        )

    return {
        "document_id": document_id,
        "filename": safe_filename,
        "message": "Document uploaded and indexed successfully!",
        "text_length": len(extracted_text),
        "chunks_indexed": chunks_indexed,
    }


@app.post("/ask")
async def ask_question(request: QuestionRequest):
    """Answer a question using only the selected document."""

    document_dir = VECTORSTORE_DIR / request.document_id

    if not document_dir.exists():
        raise HTTPException(
            status_code=404,
            detail="The selected document was not found.",
        )

    chunks = retrieve_from_saved_index(
        request.question,
        request.document_id,
        top_k=5,
    )

    if not chunks:
        return {
            "question": request.question,
            "answer": (
                "I could not find relevant information "
                "in the selected document."
            ),
        }

    answer = generate_answer(
        request.question,
        chunks,
    )

    return {
        "question": request.question,
        "answer": answer,
    }
