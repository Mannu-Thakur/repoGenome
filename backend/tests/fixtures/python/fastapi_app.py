from fastapi import FastAPI

app = FastAPI()

@app.get("/users")
def get_users():
    return [{"id": 1}]

@app.post("/users")
def create_user():
    pass
