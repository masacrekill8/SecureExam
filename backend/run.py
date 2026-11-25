from pathlib import Path

from dotenv import load_dotenv

project_root = Path(__file__).resolve().parents[1]

load_dotenv(project_root / ".env")

from app import create_app

app = create_app()


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
