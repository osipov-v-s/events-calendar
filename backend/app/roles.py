from typing import Literal

UserRole = Literal["USER", "MODERATOR"]
Role = UserRole | Literal["ADMIN"]
