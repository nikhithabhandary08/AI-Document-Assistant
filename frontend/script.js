
const API_URL = "https://ai-document-assistant-417r.onrender.com";

const fileInput = document.getElementById("fileInput");
const fileLabel = document.getElementById("fileLabel");
const fileHint = document.getElementById("fileHint");
const uploadButton = document.getElementById("uploadButton");
const uploadStatus = document.getElementById("uploadStatus");

const questionInput = document.getElementById("questionInput");
const askButton = document.getElementById("askButton");
const answerContainer = document.getElementById("answerContainer");
const askedQuestion = document.getElementById("askedQuestion");
const answer = document.getElementById("answer");

let currentDocumentId = null;

function setUploadStatus(message, type = "") {
    uploadStatus.textContent = message;
    uploadStatus.className = `status-message ${type}`.trim();
}

function setButtonText(button, text) {
    const label = button.querySelector(".button-label");
    if (label) label.textContent = text;
}

function showConversation(question, response) {
    askedQuestion.textContent = question;
    answer.textContent = response;
    answerContainer.hidden = false;
}

fileInput.addEventListener("change", () => {
    const file = fileInput.files[0];

    if (!file) {
        fileLabel.textContent = "Choose a PDF file";
        fileHint.textContent = "PDF documents only";
        return;
    }

    fileLabel.textContent = file.name;
    fileHint.textContent = "Selected file · Ready to upload";
    setUploadStatus("");
});

uploadButton.addEventListener("click", async () => {
    const file = fileInput.files[0];

    if (!file) {
        setUploadStatus("Please select a PDF file first.", "error");
        return;
    }

    if (!file.name.toLowerCase().endsWith(".pdf")) {
        setUploadStatus("Please select a PDF file.", "error");
        return;
    }

    const formData = new FormData();
    formData.append("file", file);

    uploadButton.disabled = true;
    setButtonText(uploadButton, "Uploading...");
    setUploadStatus("Uploading and preparing your document...", "loading");

    try {
        const response = await fetch(`${API_URL}/documents/upload`, {
            method: "POST",
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Upload failed.");
        }

        currentDocumentId = data.document_id;

        // Deliberately do not display the indexed chunk count.
        setUploadStatus(
            `${data.filename || file.name} uploaded successfully. You can now ask questions.`,
            "success"
        );

        // Start a fresh conversation for the newly uploaded document.
        questionInput.value = "";
        askedQuestion.textContent = "";
        answer.textContent = "";
        answerContainer.hidden = true;

    } catch (error) {
        currentDocumentId = null;
        setUploadStatus(`Upload failed: ${error.message}`, "error");
    } finally {
        uploadButton.disabled = false;
        setButtonText(uploadButton, "Upload document");
    }
});

askButton.addEventListener("click", async () => {
    const question = questionInput.value.trim();

    if (!question) {
        showConversation("", "Please enter a question.");
        return;
    }

    if (!currentDocumentId) {
        showConversation("", "Please upload a document before asking a question.");
        return;
    }

    askButton.disabled = true;
    setButtonText(askButton, "Thinking...");
    showConversation(question, "Finding the answer in your document...");
    answerContainer.setAttribute("aria-busy", "true");

    try {
        const response = await fetch(`${API_URL}/ask`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                question: question,
                document_id: currentDocumentId
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Failed to get an answer.");
        }

        showConversation(question, data.answer);
        questionInput.value = "";

    } catch (error) {
        // Keep the question in the input if the request fails.
        showConversation(question, `Unable to get an answer: ${error.message}`);
    } finally {
        askButton.disabled = false;
        setButtonText(askButton, "Ask question");
        answerContainer.setAttribute("aria-busy", "false");
    }
});

questionInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        askButton.click();
    }
});
