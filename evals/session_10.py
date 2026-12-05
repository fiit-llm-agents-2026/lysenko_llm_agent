from research import stub_search


CASES = (
    ("Where is the chill class on Tuesday?", "[Doc 1] "),
    ("Where is LLM Agents on Friday?", "[Doc 2] "),
    ("Can I study Computer Vision in room 301?", "[Doc 3] "),
    ("What is the schedule for Board Game Theory?", "[Doc 4] "),
    ("When does the functional programming class start?", "[Doc 5] "),
    ("The student cannot attend until 16:00. Which time filter applies?", "[Doc 6] "),
    ("How many spaces are still open before I enroll?", "[Doc 7] "),
    ("Can I register for a course on marine biology?", "No documents matched."),
)

if __name__ == "__main__":
    correct = sum(stub_search(query).startswith(expected) for query, expected in CASES)
    print(100 * correct / len(CASES))
