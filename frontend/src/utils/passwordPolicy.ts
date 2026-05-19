const SPECIAL_CHARS_RE = /[!@#$%^&*(),.?":{}|<>]/;

export type PasswordRequirements = {
  minLength: boolean;
  uppercase: boolean;
  lowercase: boolean;
  digit: boolean;
  special: boolean;
};

export function getPasswordRequirements(password: string): PasswordRequirements {
  return {
    minLength: password.length >= 8,
    uppercase: /[A-Z]/.test(password),
    lowercase: /[a-z]/.test(password),
    digit: /\d/.test(password),
    special: SPECIAL_CHARS_RE.test(password),
  };
}

export function isPasswordValid(password: string): boolean {
  const requirements = getPasswordRequirements(password);
  return Object.values(requirements).every(Boolean);
}
