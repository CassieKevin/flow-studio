from fastapi import FastAPI


app = FastAPI(title="Flow Studio")


@app.get("/api/health")
def health():
    return {"status": "ok", "stage": "starter"}
