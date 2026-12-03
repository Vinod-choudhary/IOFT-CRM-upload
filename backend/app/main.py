from fastapi import FastAPI

app = FastAPI(
    title="IOFT CRM API",
    description="Institutional Operations and Field Training CRM",
    version="1.0.0"
)

@app.get("/")
def root():
    return {
        "message": "IOFT CRM API is running successfully"
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }