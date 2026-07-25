from agents.intent_classifier import classify_intent
from agents.agent_executor import handle_query

# Mock DB session and User ID (not needed for this specific test as we expect a static string)
mock_db = None
mock_user_id = 123
mock_role = "student"
mock_profile_id = "STU001"

test_queries = [
    "I want to request leave",
    "I need a sick leave for tomorrow",
    "Can I take a day off?",
    "attendance please"
]

print("Testing Voice Intent Classification...")
for query in test_queries:
    intent = classify_intent(query)
    print(f"Query: '{query}' -> Intent: {intent}")
    
    if intent == "leave_request":
        response = handle_query(mock_db, mock_user_id, query, mock_role, mock_profile_id)
        print(f"Response: {response}")
        if "opened the leave request form" in response:
            print("[PASS] Action Triggered Correctly")
        else:
            print("[FAIL] Action Trigger Failed")
    print("-" * 30)
