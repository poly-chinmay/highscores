import requests
import time
import sys
import statistics

BASE_URL = "http://localhost:8000"
ITERATIONS = 20

def measure_latency():
    print("=============================================")
    print(f"  Adaptive Engine Performance Benchmark")
    print(f"  Measuring {ITERATIONS} local iterations via HTTP")
    print("=============================================\n")

    # Storage arrays for latencies
    session_start_times = []
    fetch_question_times = []
    submit_answer_times = []

    print(f"Running {ITERATIONS} test cycles...")

    # Shared target pool for answers
    mock_student = "perf_evaluator"
    topic = "Algebra"

    try:
        for _ in range(ITERATIONS):
            # 1. Measure POST /session/start
            start_t = time.perf_counter()
            res_start = requests.post(f"{BASE_URL}/session/start", json={
                "student_id": mock_student,
                "topic": topic,
                "max_questions": 5
            })
            res_start.raise_for_status()
            session_start_times.append((time.perf_counter() - start_t) * 1000)
            
            session_id = res_start.json()["session_id"]

            # 2. Measure GET /question/next
            start_t = time.perf_counter()
            res_next = requests.get(f"{BASE_URL}/question/next/{session_id}")
            res_next.raise_for_status()
            fetch_question_times.append((time.perf_counter() - start_t) * 1000)
            
            q_id = res_next.json()["question_id"]

            # 3. Measure POST /answer/submit
            start_t = time.perf_counter()
            res_ans = requests.post(f"{BASE_URL}/answer/submit", json={
                "session_id": session_id,
                "question_id": q_id,
                "answer": "C"
            })
            res_ans.raise_for_status()
            submit_answer_times.append((time.perf_counter() - start_t) * 1000)

    except requests.exceptions.ConnectionError:
        print(f"FATAL: Could not connect to {BASE_URL}. Start uvicorn server first.")
        sys.exit(1)

    # Calculate metrics
    def print_metric(name, times):
        avg = statistics.mean(times)
        p90 = statistics.quantiles(times, n=10)[8] if len(times) > 1 else times[0]
        print(f"{name:<20} | Avg: {avg:>6.2f} ms | P90: {p90:>6.2f} ms")

    print("\n--- RESULTS ---")
    print_metric("Session Creation", session_start_times)
    print_metric("Next Question Fetch", fetch_question_times)
    print_metric("Answer Submission", submit_answer_times)
    print("\nBenchmark completed successfully.")

if __name__ == "__main__":
    measure_latency()
