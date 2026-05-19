import re

PASSWORD_MIN_LENGTH = 8
SPECIAL_CHARS_RE = re.compile(r'[!@#$%^&*(),.?":{}|<>]')


def password_requirement_errors(password: str) -> list[str]:
    errors: list[str] = []
    if len(password) < PASSWORD_MIN_LENGTH:
        errors.append("A senha deve ter pelo menos 8 caracteres.")
    if not re.search(r"[A-Z]", password):
        errors.append("A senha deve conter pelo menos uma letra maiuscula.")
    if not re.search(r"[a-z]", password):
        errors.append("A senha deve conter pelo menos uma letra minuscula.")
    if not re.search(r"\d", password):
        errors.append("A senha deve conter pelo menos um numero.")
    if not SPECIAL_CHARS_RE.search(password):
        errors.append(
            'A senha deve conter pelo menos um caractere especial (!@#$%^&*(),.?":{}|<>).'
        )
    return errors


def validate_password_strength(password: str) -> str:
    errors = password_requirement_errors(password)
    if errors:
        raise ValueError(" ".join(errors))
    return password
