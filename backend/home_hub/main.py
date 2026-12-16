import time
from home_hub import HomeHub
from dotenv import load_dotenv
from pathlib import Path

def main():
    env_path = Path(__file__).resolve().parent / ".env"
    load_dotenv(env_path)

    hub = HomeHub()

    try:
        hub.start()

        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        print("[HUB] Shutdown requested.")

    finally:
        hub.stop()
        print("[HUB] Home Hub stopped.")


if __name__ == "__main__":
    main()