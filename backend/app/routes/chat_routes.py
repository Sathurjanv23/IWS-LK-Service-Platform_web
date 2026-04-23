from fastapi import APIRouter, HTTPException
from app.database import tasks_collection

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("/")
def chat_bot(data: dict):
    message = data.get("message", "").lower().strip()

    if not message:
        raise HTTPException(status_code=400, detail="Message is required")

    all_tasks = list(tasks_collection.find())

    if not all_tasks:
        return {"reply": "No jobs available right now."}

    # location based search
    known_locations = [
        "panadura",
        "colombo",
        "gampaha",
        "kalutara",
        "kandy",
        "jaffna",
        "kegalle",
    ]

    for location in known_locations:
        if location in message:
            matched_tasks = [
                task
                for task in all_tasks
                if task.get("town", "").lower() == location
                or task.get("district", "").lower() == location
            ]

            if matched_tasks:
                reply_lines = [
                    f"Currently, there are {len(matched_tasks)} job opportunities in {location.title()}:\n"
                ]

                for task in matched_tasks[:3]:
                    reply_lines.append(
                        f"{task.get('title', 'Untitled Task')}\n"
                        f"Budget: Rs.{task.get('budget', 'N/A')}\n"
                        f"Category: {task.get('category', 'N/A')}\n"
                        f"Location: {task.get('town', 'N/A')}, {task.get('district', 'N/A')}\n"
                    )

                return {"reply": "\n".join(reply_lines)}

            return {"reply": f"No jobs found in {location.title()}."}

    # category based search
    known_categories = [
        "plumbing",
        "electrical",
        "masonry",
        "cleaning",
        "carpentry",
        "house painting",
    ]

    for category in known_categories:
        if category in message:
            matched_tasks = [
                task
                for task in all_tasks
                if task.get("category", "").lower() == category
            ]

            if matched_tasks:
                reply_lines = [f"Available {category.title()} jobs:\n"]

                for task in matched_tasks[:3]:
                    reply_lines.append(
                        f"{task.get('title', 'Untitled Task')} - Rs.{task.get('budget', 'N/A')} "
                        f"({task.get('town', 'N/A')}, {task.get('district', 'N/A')})"
                    )

                return {"reply": "\n".join(reply_lines)}

            return {"reply": f"No {category.title()} jobs available right now."}

    # greeting / general questions
    if any(word in message for word in ["hi", "hello", "hey"]):
        return {
            "reply": "Hello 👋 You can ask me about jobs by location or category. Example: 'jobs in panadura' or 'plumbing jobs'."
        }

    # latest jobs fallback
    latest_tasks = all_tasks[:3]
    reply_lines = ["Here are some available jobs:\n"]

    for task in latest_tasks:
        reply_lines.append(
            f"{task.get('title', 'Untitled Task')} - Rs.{task.get('budget', 'N/A')} "
            f"({task.get('town', 'N/A')}, {task.get('district', 'N/A')})"
        )

    return {"reply": "\n".join(reply_lines)}