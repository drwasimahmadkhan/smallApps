"""System & Maintenance suite — every System & Maintenance app in one window: search, pick one, and it opens as its own app."""
SUITE = "system-maintenance"

if __name__ == "__main__":
    from smallapps_win.suite_gui import main

    main(SUITE)
