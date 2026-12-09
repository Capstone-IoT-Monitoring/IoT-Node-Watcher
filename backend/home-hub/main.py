
from home_hub import HomeHub


def main():
    hub = HomeHub()

    try:
        hub.start()

        print("Home Hub started.")
        print("Commands: on, off, exit")

        while True:
            command = input("Enter command: ").strip().lower()

            if command == "on":
                hub.control_sonoff("on")

            elif command == "off":
                hub.control_sonoff("off")

            elif command == "exit":
                break

            else:
                print("Invalid command.")

    except KeyboardInterrupt:
        print("\nShutting down Home Hub...")

    finally:
        hub.stop()
        print("Home Hub stopped.")


if __name__ == "__main__":
    main()
