// Uzbek phone numbers: +998 and nine digits. The CRM normalises the same way
// (crm/core/schemas.py clean_phone), so what passes here passes there.
export function normalizePhone(raw: string): string {
  const digits = raw.replace(/[^\d+]/g, "");
  if (digits.startsWith("+")) return digits;
  if (digits.startsWith("998")) return `+${digits}`;
  if (digits.length === 9) return `+998${digits}`;
  return digits;
}

export function isValidUzPhone(raw: string): boolean {
  return /^\+998\d{9}$/.test(normalizePhone(raw));
}

export function formatPhoneInput(raw: string): string {
  const normalized = normalizePhone(raw);
  const m = /^\+998(\d{0,2})(\d{0,3})(\d{0,2})(\d{0,2})$/.exec(normalized);
  if (!m) return raw;
  return ["+998", m[1], m[2], m[3], m[4]].filter(Boolean).join(" ");
}
