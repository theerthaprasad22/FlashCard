class CardNotFoundException(Exception):
    def __init__(self, card_id):
        super().__init__(f"Card not found: {card_id}")


class DeckNotFoundException(Exception):
    def __init__(self, deck_id):
        super().__init__(f"Deck not found: {deck_id}")


class EmailAlreadyExistsException(Exception):
    def __init__(self, email):
        super().__init__(f"Email already registered: {email}")


class InvalidCredentialsException(Exception):
    def __init__(self):
        super().__init__("Invalid email or password")


class InvalidTokenException(Exception):
    def __init__(self, message):
        super().__init__(message)


class RateLimitExceededException(Exception):
    def __init__(self, message):
        super().__init__(message)
