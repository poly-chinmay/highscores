class SessionNotFoundError(Exception):
    """Raised when a requested session ID does not exist."""
    pass

class QuestionExhaustionError(Exception):
    """Raised when the session hits max questions or the item bank runs out."""
    pass
