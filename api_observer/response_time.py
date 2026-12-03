import time


def calculate_response_time(start_time):
    return round((time.perf_counter() - start_time) * 1000, 2)
