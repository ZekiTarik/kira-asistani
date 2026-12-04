from fastapi import FastAPI

# The title appears on the auto-generated documentation page (/docs).
app = FastAPI(title="Kira Asistanı API")


# Health check: lets us (and the hosting platform) see that the server is up.
@app.get("/health")
def health():
    return {"status": "ok"}
