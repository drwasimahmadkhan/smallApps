"""Business suite — every Business app in one window: search, pick one, and it opens as its own app."""
SUITE = "business"

if __name__ == "__main__":
    from smallapps_win.suite_gui import main

    main(SUITE)
