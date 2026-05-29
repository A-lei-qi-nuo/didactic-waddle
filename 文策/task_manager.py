from datetime import datetime

from document_handler import EditAction


class TaskItem:
    def __init__(self, name, description="", task_type="edit"):
        self.id = datetime.now().strftime("%Y%m%d%H%M%S%f")
        self.name = name
        self.description = description
        self.task_type = task_type
        self.status = "pending"
        self.created_at = datetime.now()
        self.edit_actions = []

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "task_type": self.task_type,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
            "edit_actions": [a.to_dict() for a in self.edit_actions],
        }

    @classmethod
    def from_dict(cls, data):
        task = cls(data["name"], data.get("description", ""), data.get("task_type", "edit"))
        task.id = data["id"]
        task.status = data.get("status", "pending")
        task.created_at = datetime.fromisoformat(data["created_at"])
        task.edit_actions = [EditAction.from_dict(a) for a in data.get("edit_actions", [])]
        return task
