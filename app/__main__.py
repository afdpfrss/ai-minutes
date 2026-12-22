import uvicorn

if __name__ == "__main__":
    import os
    uvicorn.run("app.web:app_factory", factory=True, host="127.0.0.1",
                port=int(os.environ.get("PORT", "4316")))
