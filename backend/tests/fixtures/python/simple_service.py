class UserService:
    def __init__(self):
        self.users = []
        
    def get_user(self, user_id: int):
        return [u for u in self.users if u.id == user_id]

def global_helper():
    pass
