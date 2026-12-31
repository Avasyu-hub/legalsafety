"""JurisPath: legal navigation for India."""
import os
import time

# Deadlines and dates are for people in India, wherever the server runs. Timestamps are stored in UTC.
os.environ["TZ"] = "Asia/Kolkata"
if hasattr(time, "tzset"):
    time.tzset()
