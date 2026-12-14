import time
from home_hub import HomeHub


def main():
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