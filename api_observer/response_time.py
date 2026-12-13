import time


def calculate_response_time(start_time):
    """Calculate elapsed response time in milliseconds.

    Args:
        start_time (float): Start timestamp from time.perf_counter().

    Returns:
        float: Elapsed time in milliseconds, rounded to two decimal places.
    """

    return round((time.perf_counter() - start_time) * 1000, 2)
