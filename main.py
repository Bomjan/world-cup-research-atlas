"""PyCharm's existing Run configuration launches the research dashboard."""

import os
from app import app

if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"),
            port=int(os.environ.get("PORT", 8050)), debug=False)
