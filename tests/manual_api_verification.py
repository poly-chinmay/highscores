import requests
import time
import json
import sys

BASE_URL = "http://localhost:8000"

def run_verification():
    print("=============================================")
    print("  AI-Driven Adaptive Diagnostic Engine")
    print("  Interactive API Verification Demo")
    print("=============================================\n")

    # 1. Start a Session
    print("[1] Initializing New Session...")
    start_payload = {
        "student_id": "evaluator_demo",
        "topic": "Algebra",
        "max_questions": 3
    }
    
    try:
        res = requests.post(f"{BASE_URL}/session/start", json=start_payload)
        res.raise_for_status()
        session_data = res.json()
    except requests.exceptions.ConnectionError:
        print(f"FATAL: Could not connect to {BASE_URL}. Ensure uvicorn app.main:app is running.")
        sys.exit(1)

    session_id = session_data["session_id"]
    current_ability = session_data["current_ability"]
    print(f"    -> Session ID: {session_id}")
    print(f"    -> Initial Ability (θ): {current_ability:.4f}")
    print(f"    -> Session locked to {session_data['max_questions']} questions.\n")

    # 2 & 3. Fetch Next Question and Submit Answer (3 Times)
    for i in range(1, 4):
        print(f"[Item {i}] Requesting optimal adaptive question (closest to θ: {current_ability:.4f})...")
        res = requests.get(f"{BASE_URL}/question/next/{session_id}")
        
        if res.status_code == 422:
            print("    -> Question limit reached.")
            break
            
        res.raise_for_status()
        question = res.json()
        
        q_id = question["question_id"]
        # Note: True item difficulty (b) is strictly secured on the backend per IRT best practices
        print(f"    -> Selected Question ID: {q_id}")
        print(f"    -> Topic: {question['topic']}")
        print(f"    -> Prompt: {question['prompt'][:65]}...")
        
        # We submit 'B' deterministically to simulate a student attempt
        student_choice = "B"
        print(f"    -> Student submits answer: '{student_choice}'")
        
        ans_payload = {
            "session_id": session_id,
            "question_id": q_id,
            "answer": student_choice
        }
        res = requests.post(f"{BASE_URL}/answer/submit", json=ans_payload)
        res.raise_for_status()
        ans_result = res.json()
        
        # Update our tracking ability for the next loop's print
        current_ability = ans_result["updated_ability"]
        
        print(f"    -> Graded: {'CORRECT' if ans_result['is_correct'] else 'INCORRECT'}")
        print(f"    -> Updated Latent Ability (θ): {current_ability:.4f}\n")
        
        time.sleep(0.5)

    # 4. Fetch Final Summary
    print("[Final] Retrieving Completed Session Summary...")
    res = requests.get(f"{BASE_URL}/session/result/{session_id}")
    res.raise_for_status()
    summary = res.json()
    
    # Prettify the structured readout
    print("    -> Output Payload:")
    print(json.dumps(summary, indent=4))
    
    print("\n=============================================")
    print("  Verification Sequence Complete")
    print("=============================================\n")

if __name__ == "__main__":
    run_verification()
